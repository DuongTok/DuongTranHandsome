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
        capture_timeout_sec: int = 15,
        mirror_preview: bool = False,
    ) -> None:
        self.digicam_url = digicam_url.rstrip("/")
        self.digicam_exe_dir = digicam_exe_dir
        self.live_view_enabled = live_view_enabled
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
                size = path.stat().st_size
                if size > 10_000 and size == last_size:
                    return True
                last_size = size
            time.sleep(0.2)
        return path.is_file() and path.stat().st_size > 10_000

    def _capture_via_webserver(self, output_path: Path) -> None:
        # Prefer CameraControlRemoteCmd.exe /c capture <output_path> when available
        if self._install_dir is not None:
            remote_exe = self._install_dir / "CameraControlRemoteCmd.exe"
            if remote_exe.is_file():
                creationflags = subprocess.CREATE_NO_WINDOW if sys.platform.startswith("win") else 0
                proc = subprocess.run(
                    [str(remote_exe), "/c", "capture", str(output_path)],
                    capture_output=True,
                    text=True,
                    timeout=self.capture_timeout_sec,
                    check=False,
                    creationflags=creationflags,
                )
                if proc.returncode == 0 and self._wait_for_stable_file(output_path, 4.0):
                    return

        # Fallback: pure HTTP Webserver capture + download lastcaptured image
        prev_file = self._http_get_text("/?slc=get&param1=lastcaptured", timeout=2.0) or ""
        res = self._http_get_text("/?CMD=Capture", timeout=float(self.capture_timeout_sec))
        if res is None:
            raise CameraDisconnectedError("Không gửi được lệnh chụp tới digiCamControl Webserver.")

        deadline = time.monotonic() + self.capture_timeout_sec
        captured_name = ""
        while time.monotonic() < deadline:
            current = self._http_get_text("/?slc=get&param1=lastcaptured", timeout=2.0) or ""
            if current and current != prev_file and current not in ("?", "-"):
                captured_name = current
                break
            time.sleep(0.25)

        if not captured_name:
            raise CameraError(
                "Máy ảnh Canon không trả về file ảnh mới trong thời gian chờ. "
                "Kiểm tra lấy nét (AF/MF), thẻ nhớ và dây USB."
            )

        # If digiCamControl returned a local absolute path, copy directly; else download via HTTP /image/<name>
        maybe_local = Path(captured_name)
        if maybe_local.is_file() and maybe_local.stat().st_size > 10_000:
            shutil.copy2(maybe_local, output_path)
            return

        encoded = urllib.parse.quote(Path(captured_name).name)
        img_bytes = self._http_get(f"/image/{encoded}", timeout=float(self.capture_timeout_sec))
        if not img_bytes or len(img_bytes) < 10_000:
            raise CameraError(f"Tải file ảnh '{captured_name}' từ digiCamControl thất bại.")
        output_path.write_bytes(img_bytes)

    def _capture_via_cli(self, output_path: Path) -> None:
        if self._install_dir is None:
            raise CameraDisconnectedError("Không tìm thấy thư mục cài đặt digiCamControl.")
        cmd_exe = self._install_dir / "CameraControlCmd.exe"
        creationflags = subprocess.CREATE_NO_WINDOW if sys.platform.startswith("win") else 0
        proc = subprocess.run(
            [str(cmd_exe), "/filename", str(output_path), "/capture"],
            capture_output=True,
            text=True,
            timeout=self.capture_timeout_sec,
            check=False,
            creationflags=creationflags,
        )
        if proc.returncode != 0 or not self._wait_for_stable_file(output_path, 3.0):
            err_detail = (proc.stderr or proc.stdout or "").strip()
            raise CameraError(f"Chụp ảnh qua CameraControlCmd thất bại: {err_detail}")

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

                # Validate JPEG & normalize EXIF rotation
                with Image.open(target) as img:
                    normalized = ImageOps.exif_transpose(img).convert("RGB")
                    self._actual_resolution = (normalized.width, normalized.height)
                    if output_path is not None:
                        normalized.save(output_path, format="JPEG", quality=95, subsampling=0)
                    arr = np.asarray(normalized, dtype=np.uint8)
                return arr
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
