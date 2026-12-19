"""Real Canon DSLR CameraProvider powered by digiCamControl (HTTP Live View + USB Shutter Capture)."""

from __future__ import annotations

import io
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from app.camera.base import CameraDisconnectedError, CameraError, CameraProvider
from app.core.config import get_project_root
from app.core.logger import get_logger
from app.core.models import CameraInfo

logger = get_logger("camera.canon")


def find_digicamcontrol_dir(configured_dir: str = "") -> Path | None:
    """Locate digiCamControl installation folder on Windows."""
    candidates: list[Path] = []
    if configured_dir.strip():
        candidates.append(Path(configured_dir.strip()))
    candidates.extend(
        [
            Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "digiCamControl",
            Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "digiCamControl",
            get_project_root() / "tools" / "digiCamControl",
        ]
    )
    for folder in candidates:
        if folder.is_dir() and (
            (folder / "CameraControl.exe").is_file()
            or (folder / "CameraControlCmd.exe").is_file()
        ):
            return folder
    which_cmd = shutil.which("CameraControlCmd.exe")
    if which_cmd:
        return Path(which_cmd).parent
    return None


class CanonDSLRProvider(CameraProvider):
    """Controls real Canon EOS DSLR/Mirrorless cameras over USB via digiCamControl.

    Supports two operating modes automatically:
    1. Webserver mode (preferred): digiCamControl (`CameraControl.exe`) running with Webserver
       on http://127.0.0.1:5513 -> provides real DSLR Live View (`liveview.jpg`) + full-res
       shutter capture and file download.
    2. Standalone CLI mode: uses `CameraControlCmd.exe` directly when `CameraControl.exe`
       is not running -> triggers real DSLR shutter and downloads full-res JPEG (no Live View).

    Never emulates DSLR capture with webcam frames.
    """

    def __init__(
        self,
        digicam_url: str = "http://127.0.0.1:5513",
        digicam_exe_dir: str = "",
        live_view_enabled: bool = True,
        use_autofocus: bool = False,
        capture_timeout_sec: int = 15,
        mirror_preview: bool = False,
    ) -> None:
        self.digicam_url = digicam_url.rstrip("/")
        self.digicam_exe_dir = digicam_exe_dir
        self.live_view_enabled = live_view_enabled
        self.use_autofocus = use_autofocus
        self.capture_timeout_sec = max(5, int(capture_timeout_sec))
        self.mirror_preview = mirror_preview

        self._lock = threading.RLock()
        self._connected = False
        self._mode = "none"  # "webserver" | "cli" | "none"
        self._camera_name = "Canon EOS DSLR"
        self._actual_resolution = (5184, 3456)
        self._install_dir: Path | None = None
        self._last_error = ""
        self._live_view_started = False
        self._consecutive_lv_failures = 0

    @property
    def last_error(self) -> str:
        return self._last_error

    @property
    def install_dir(self) -> Path | None:
        return find_digicamcontrol_dir(self.digicam_exe_dir)

    def _http_get(self, path: str, timeout: float = 2.0) -> bytes | None:
        url = f"{self.digicam_url}{path}"
        try:
            with urllib.request.urlopen(url, timeout=timeout) as resp:
                if resp.status == 200:
                    return resp.read()
        except Exception as exc:
            logger.debug("digiCamControl HTTP GET %s failed: %s", url, exc)
        return None

    def _http_get_text(self, path: str, timeout: float = 2.0) -> str | None:
        raw = self._http_get(path, timeout=timeout)
        if raw is None:
            return None
        return raw.decode("utf-8", errors="replace").strip()

    def _probe_webserver_camera(self) -> str | None:
        """Query digiCamControl HTTP Webserver for an active Canon camera name."""
        resp = self._http_get_text("/?slc=get&param1=camera", timeout=2.0)
        if resp is None:
            return None
        cleaned = resp.strip().strip('"').strip()
        lower = cleaned.lower()
        if not cleaned or "no camera" in lower or "error" in lower or "unknown" == lower or "<html" in lower:
            # Fallback check: list cameras endpoint
            resp2 = self._http_get_text("/?slc=list&param1=cameras", timeout=2.0)
            if not resp2:
                return None
            lines = [ln.strip() for ln in resp2.splitlines() if ln.strip() and "<" not in ln]
            if not lines or "no camera" in lines[0].lower():
                return None
            return lines[0]
        return cleaned

    def _probe_cli_camera(self, exe_dir: Path) -> str | None:
        cmd_exe = exe_dir / "CameraControlCmd.exe"
        if not cmd_exe.is_file():
            return None
        creationflags = subprocess.CREATE_NO_WINDOW if sys.platform.startswith("win") else 0
        try:
            proc = subprocess.run(
                [str(cmd_exe), "/list", "cameras"],
                capture_output=True,
                text=True,
                timeout=6,
                check=False,
                creationflags=creationflags,
            )
            out = (proc.stdout or "") + "\n" + (proc.stderr or "")
            for line in out.splitlines():
                s = line.strip()
                if "canon" in s.lower() or "eos" in s.lower():
                    return s
        except Exception as exc:
            logger.debug("CameraControlCmd probe failed: %s", exc)
        return None

    def connect(self) -> bool:
        with self._lock:
            self.disconnect()
            self._install_dir = find_digicamcontrol_dir(self.digicam_exe_dir)
            self._last_error = ""

            # 1. Try digiCamControl Webserver mode (supports Live View + Capture)
            cam_name = self._probe_webserver_camera()
            if cam_name:
                self._camera_name = cam_name
                self._mode = "webserver"
                self._connected = True
                self._live_view_started = False
                self._consecutive_lv_failures = 0
                if self.live_view_enabled:
                    self._http_get("/?CMD=LiveViewWnd_Show", timeout=2.5)
                    self._live_view_started = True
                logger.info("Connected Canon DSLR via digiCamControl Webserver: %s", cam_name)
                return True

            # 2. Try standalone CLI mode if digiCamControl is installed
            if self._install_dir is not None:
                cli_name = self._probe_cli_camera(self._install_dir)
                if cli_name:
                    self._camera_name = cli_name
                    self._mode = "cli"
                    self._connected = True
                    logger.info("Connected Canon DSLR via CameraControlCmd CLI: %s", cli_name)
                    return True
                self._last_error = (
                    "Đã tìm thấy digiCamControl nhưng chưa phát hiện máy ảnh Canon qua USB. "
                    "Hãy bật nguồn máy ảnh Canon, tắt EOS Utility, mở digiCamControl và bật Webserver (cổng 5513)."
                )
            else:
                self._last_error = (
                    "Chưa cài digiCamControl trên máy tính (cài miễn phí bằng: winget install dukus.digiCamControl). "
                    "Cắm máy ảnh Canon qua cáp USB rồi mở digiCamControl bật Webserver (cổng 5513)."
                )

            self._connected = False
            self._mode = "none"
            logger.warning("Canon connect failed: %s", self._last_error)
            return False

    def disconnect(self) -> None:
        with self._lock:
            if self._connected and self._mode == "webserver" and self._live_view_started:
                self._http_get("/?CMD=LiveViewWnd_Hide", timeout=1.0)
            self._connected = False
            self._mode = "none"
            self._live_view_started = False
            self._consecutive_lv_failures = 0

    def is_connected(self) -> bool:
        with self._lock:
            return self._connected

    def get_frame(self) -> np.ndarray | None:
        with self._lock:
            if not self._connected or self._mode != "webserver" or not self.live_view_enabled:
                return None
            raw = self._http_get("/liveview.jpg", timeout=1.5)
            if not raw or len(raw) < 512:
                self._consecutive_lv_failures += 1
                if self._consecutive_lv_failures == 6:
                    # Gently re-open Live View in case shutter release paused it
                    self._http_get("/?CMD=LiveViewWnd_Show", timeout=1.5)
                if self._consecutive_lv_failures >= 25:
                    # Verify camera health before declaring disconnect
                    if self._probe_webserver_camera() is None:
                        self._connected = False
                        self._last_error = "Mất kết nối với máy ảnh Canon / digiCamControl."
                        logger.error(self._last_error)
                    else:
                        self._consecutive_lv_failures = 0
                return None

            self._consecutive_lv_failures = 0
            try:
                with Image.open(io.BytesIO(raw)) as img:
                    rgb_img = img.convert("RGB")
                    if self.mirror_preview:
                        rgb_img = ImageOps.mirror(rgb_img)
                    return np.asarray(rgb_img, dtype=np.uint8)
            except Exception as exc:
                logger.debug("Failed to decode Canon liveview.jpg: %s", exc)
                return None

    def _wait_for_stable_file(self, path: Path, timeout_sec: float) -> bool:
        deadline = time.monotonic() + timeout_sec
        last_size = -1
        while time.monotonic() < deadline:
            if path.is_file():
                try:
                    size = path.stat().st_size
                    if size > 10_000 and size == last_size:
                        with path.open("rb") as f:
                            f.read(16)
                        return True
                    last_size = size
                except PermissionError:
                    pass
            time.sleep(0.15)
        return path.is_file() and path.stat().st_size > 10_000

    def _run_remote_cmd(self, remote_exe: Path, args: list[str]) -> tuple[bool, str]:
        creationflags = subprocess.CREATE_NO_WINDOW if sys.platform.startswith("win") else 0
        proc = subprocess.run(
            [str(remote_exe), *args],
            capture_output=True,
            text=True,
            timeout=self.capture_timeout_sec,
            check=False,
            creationflags=creationflags,
        )
        out = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
        ok = proc.returncode == 0 and "response:error" not in out.lower()
        return ok, out

    def _configure_session_output(self, remote_exe: Path | None, target: Path) -> str:
        """Set digiCamControl session folder & filename stem so capturenoaf writes directly to target."""
        folder_str = str(target.parent.resolve())
        stem_str = target.stem
        enc_folder = urllib.parse.quote(folder_str, safe="")
        enc_stem = urllib.parse.quote(stem_str, safe="")

        self._http_get_text(f"/?slc=set&param1=session.folder&param2={enc_folder}", timeout=2.0)
        self._http_get_text(f"/?slc=set&param1=session.filenametemplate&param2={enc_stem}", timeout=2.0)

        cur_folder = (self._http_get_text("/?slc=get&param1=session.folder", timeout=1.5) or "").strip()
        cur_stem = (self._http_get_text("/?slc=get&param1=session.filenametemplate", timeout=1.5) or "").strip()

        folder_matches = False
        if cur_folder:
            try:
                folder_matches = Path(cur_folder).resolve() == target.parent.resolve()
            except OSError:
                folder_matches = False

        if remote_exe is not None and (not folder_matches or cur_stem != stem_str):
            if not folder_matches:
                self._run_remote_cmd(remote_exe, ["/c", "set", "session.folder", folder_str])
            if cur_stem != stem_str:
                self._run_remote_cmd(remote_exe, ["/c", "set", "session.filenametemplate", stem_str])
            cur_folder = (self._http_get_text("/?slc=get&param1=session.folder", timeout=1.5) or folder_str).strip()

        return cur_folder or folder_str

    def _copy_file_with_retry(self, src: Path, dst: Path) -> None:
        """Copy captured JPEG to dst safely with brief retries for Windows file locks."""
        try:
            if src.resolve() == dst.resolve():
                return
        except OSError:
            pass

        last_exc: Exception | None = None
        for _ in range(20):
            try:
                shutil.copy2(src, dst)
                return
            except (PermissionError, OSError) as exc:
                last_exc = exc
                time.sleep(0.15)
        raise CameraError(f"Không thể sao chép ảnh từ {src.name}: {last_exc}")

    def _find_new_local_jpeg(self, folder: Path, before_names: set[str]) -> Path | None:
        if not folder.is_dir():
            return None
        candidates: list[Path] = []
        for entry in folder.iterdir():
            if (
                entry.is_file()
                and entry.suffix.lower() in (".jpg", ".jpeg")
                and entry.name.lower() not in before_names
            ):
                candidates.append(entry)
        if not candidates:
            return None
        candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        return candidates[0]

    def _capture_via_webserver(self, output_path: Path) -> None:
        remote_exe: Path | None = None
        if self._install_dir is not None:
            candidate_exe = self._install_dir / "CameraControlRemoteCmd.exe"
            if candidate_exe.is_file():
                remote_exe = candidate_exe

        before_names = {
            p.name.lower()
            for p in output_path.parent.iterdir()
            if p.is_file() and p.suffix.lower() in (".jpg", ".jpeg")
        }
        prev_file = self._http_get_text("/?slc=get&param1=lastcaptured", timeout=1.5) or ""

        active_folder = self._configure_session_output(remote_exe, output_path)

        # Trigger shutter:
        # - Default (use_autofocus=False): instant capturenoaf (zero lens hunting, no Canon 8D01 AF error)
        # - Optional (use_autofocus=True): AF capture first, auto-fallback to capturenoaf if AF fails
        if self.use_autofocus:
            if remote_exe is not None:
                ok, out = self._run_remote_cmd(remote_exe, ["/c", "capture", str(output_path)])
                if not ok:
                    logger.warning(
                        "Canon AF capture returned error (%s); retrying with capturenoaf...",
                        out,
                    )
                    active_folder = self._configure_session_output(remote_exe, output_path)
                    ok, out = self._run_remote_cmd(remote_exe, ["/c", "capturenoaf"])
                    if not ok:
                        self._http_get_text("/?CMD=CaptureNoAf", timeout=float(self.capture_timeout_sec))
            else:
                res = self._http_get_text("/?CMD=Capture", timeout=float(self.capture_timeout_sec))
                if res is None:
                    raise CameraDisconnectedError("Không gửi được lệnh chụp tới digiCamControl Webserver.")
                if "error" in res.lower():
                    self._http_get_text("/?CMD=CaptureNoAf", timeout=float(self.capture_timeout_sec))
        else:
            if remote_exe is not None:
                ok, out = self._run_remote_cmd(remote_exe, ["/c", "capturenoaf"])
                if not ok:
                    logger.warning("capturenoaf via RemoteCmd failed (%s); trying HTTP CaptureNoAf...", out)
                    res = self._http_get_text("/?CMD=CaptureNoAf", timeout=float(self.capture_timeout_sec))
                    if res is None:
                        raise CameraDisconnectedError("Không gửi được lệnh chụp tới digiCamControl Webserver.")
            else:
                res = self._http_get_text("/?CMD=CaptureNoAf", timeout=float(self.capture_timeout_sec))
                if res is None:
                    raise CameraDisconnectedError("Không gửi được lệnh chụp tới digiCamControl Webserver.")

        # Wait for the new JPEG either directly at output_path, in output_path.parent, or via lastcaptured
        deadline = time.monotonic() + self.capture_timeout_sec
        while time.monotonic() < deadline:
            remaining = max(0.5, deadline - time.monotonic())
            if output_path.is_file() and self._wait_for_stable_file(output_path, min(2.0, remaining)):
                return

            new_local = self._find_new_local_jpeg(output_path.parent, before_names)
            if new_local is not None and self._wait_for_stable_file(new_local, min(2.0, remaining)):
                self._copy_file_with_retry(new_local, output_path)
                if new_local.resolve() != output_path.resolve():
                    new_local.unlink(missing_ok=True)
                return

            current = self._http_get_text("/?slc=get&param1=lastcaptured", timeout=1.5) or ""
            if current and current != prev_file and current not in ("?", "-"):
                local_candidates = [
                    Path(current),
                    output_path.parent / Path(current).name,
                ]
                if active_folder:
                    local_candidates.append(Path(active_folder) / Path(current).name)

                for cand in local_candidates:
                    if cand.is_file() and self._wait_for_stable_file(cand, min(2.0, remaining)):
                        self._copy_file_with_retry(cand, output_path)
                        return

                encoded = urllib.parse.quote(Path(current).name)
                img_bytes = self._http_get(f"/image/{encoded}", timeout=float(self.capture_timeout_sec))
                if img_bytes and len(img_bytes) > 10_000:
                    output_path.write_bytes(img_bytes)
                    return

            time.sleep(0.15)

        raise CameraError(
            "Máy ảnh Canon không trả về file ảnh mới trong thời gian chờ. "
            "Kiểm tra gạt lấy nét MF trên ống kính, chế độ Save to PC, pin và dây USB."
        )

    def _capture_via_cli(self, output_path: Path) -> None:
        if self._install_dir is None:
            raise CameraDisconnectedError("Không tìm thấy thư mục cài đặt digiCamControl.")
        cmd_exe = self._install_dir / "CameraControlCmd.exe"
        creationflags = subprocess.CREATE_NO_WINDOW if sys.platform.startswith("win") else 0
        capture_flag = "/capture" if self.use_autofocus else "/capturenoaf"
        proc = subprocess.run(
            [str(cmd_exe), "/filename", str(output_path), capture_flag],
            capture_output=True,
            text=True,
            timeout=self.capture_timeout_sec,
            check=False,
            creationflags=creationflags,
        )
        if proc.returncode != 0 or not self._wait_for_stable_file(output_path, 3.0):
            err_detail = (proc.stderr or proc.stdout or "").strip()
            raise CameraError(f"Chụp ảnh qua CameraControlCmd thất bại: {err_detail}")

    def _read_captured_image_with_retry(
        self, target: Path, output_path: Path | None
    ) -> np.ndarray:
        """Read captured JPEG with retry in case digiCamControl holds a brief preview lock."""
        last_exc: Exception | None = None
        for _ in range(25):
            try:
                with Image.open(target) as img:
                    orientation = img.getexif().get(274, 1)  # 274 = Orientation
                    normalized = ImageOps.exif_transpose(img).convert("RGB")
                    self._actual_resolution = (normalized.width, normalized.height)
                    arr = np.asarray(normalized, dtype=np.uint8)
                # Preserve the genuine Canon JPEG untouched unless EXIF rotation needs baking in
                if output_path is not None and orientation not in (None, 1):
                    tmp_out = output_path.with_suffix(".norm.tmp.jpg")
                    Image.fromarray(arr).save(tmp_out, format="JPEG", quality=95, subsampling=0)
                    tmp_out.replace(output_path)
                return arr
            except (PermissionError, OSError) as exc:
                last_exc = exc
                time.sleep(0.15)
        raise CameraError(f"Không đọc được file ảnh sau khi chụp ({target.name}): {last_exc}")

    def capture_photo(self, output_path: Path | None = None) -> np.ndarray:
        with self._lock:
            if not self._connected:
                raise CameraDisconnectedError("Máy ảnh Canon chưa kết nối hoặc đã mất kết nối.")

            target = output_path or (get_project_root() / "logs" / f"_tmp_canon_{int(time.time()*1000)}.jpg")
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                target.unlink()

            try:
                if self._mode == "webserver":
                    self._capture_via_webserver(target)
                elif self._mode == "cli":
                    self._capture_via_cli(target)
                else:
                    raise CameraDisconnectedError("Chế độ điều khiển Canon chưa sẵn sàng.")

                return self._read_captured_image_with_retry(target, output_path)
            finally:
                if output_path is None and target.exists():
                    target.unlink(missing_ok=True)

    def get_camera_info(self) -> CameraInfo:
        return CameraInfo(
            provider_type="canon",
            name=self._camera_name,
            device_id=self.digicam_url if self._mode == "webserver" else "USB",
            resolution=self._actual_resolution,
            connected=self.is_connected(),
            details={
                "backend": f"digiCamControl ({self._mode})",
                "live_view": self.live_view_enabled and self._mode == "webserver",
                "use_autofocus": self.use_autofocus,
                "install_found": self.install_dir is not None,
            },
        )

    def launch_digicamcontrol_gui(self) -> tuple[bool, str]:
        """Launch CameraControl.exe if installed on the system."""
        folder = self.install_dir
        if folder is None:
            return (
                False,
                "Chưa cài digiCamControl. Hãy chạy PowerShell: winget install dukus.digiCamControl",
            )
        exe = folder / "CameraControl.exe"
        if not exe.is_file():
            return False, f"Không tìm thấy {exe}"
        try:
            subprocess.Popen([str(exe)], cwd=str(folder))
            return True, f"Đã mở digiCamControl ({exe}). Hãy bật Settings → Webserver (cổng 5513)."
        except Exception as exc:
            return False, f"Không thể mở digiCamControl: {exc}"


# Backwards-compatible alias
Canon650DProvider = CanonDSLRProvider
