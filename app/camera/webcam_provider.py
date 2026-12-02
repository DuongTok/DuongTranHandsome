"""OpenCV Webcam camera provider (supports Android via Camo / DroidCam and USB webcams)."""

from __future__ import annotations

import sys
import threading
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image

from app.camera.base import CameraDisconnectedError, CameraError, CameraProvider
from app.core.logger import get_logger
from app.core.models import CameraInfo

logger = get_logger("camera.webcam")


class WebcamCameraProvider(CameraProvider):
    """Uses OpenCV VideoCapture to display Live View and capture high-quality stills."""

    def __init__(
        self,
        device_index: int = 0,
        frame_width: int = 1280,
        frame_height: int = 720,
        mirror_preview: bool = True,
        max_consecutive_failures: int = 10,
    ) -> None:
        self.device_index = device_index
        self.requested_width = frame_width
        self.requested_height = frame_height
        self.mirror_preview = mirror_preview
        self.max_consecutive_failures = max_consecutive_failures

        self._cap: cv2.VideoCapture | None = None
        self._lock = threading.RLock()
        self._connected = False
        self._consecutive_failures = 0
        self._actual_resolution = (frame_width, frame_height)
        self._backend_name = "Unknown"

    def _try_open_backend(
        self, backend: int, apply_resolution: bool, require_non_black: bool
    ) -> tuple[cv2.VideoCapture | None, tuple[int, int] | None]:
        candidate = cv2.VideoCapture(self.device_index, backend)
        if candidate is None or not candidate.isOpened():
            if candidate is not None:
                candidate.release()
            return None, None

        try:
            if apply_resolution:
                candidate.set(cv2.CAP_PROP_FRAME_WIDTH, self.requested_width)
                candidate.set(cv2.CAP_PROP_FRAME_HEIGHT, self.requested_height)

            last_frame: np.ndarray | None = None
            has_non_black = False
            # Read several warmup frames: some virtual cameras (e.g. Camo on DSHOW)
            # output all-zero black frames after CAP_PROP_FRAME_* changes.
            for _ in range(6):
                ret, frame = candidate.read()
                if ret and frame is not None and frame.size > 0:
                    last_frame = frame
                    if int(frame.max()) > 0:
                        has_non_black = True
                        break
        except cv2.error as exc:
            logger.debug(
                "OpenCV error probing index=%s backend=%s apply_res=%s: %s",
                self.device_index,
                backend,
                apply_resolution,
                exc,
            )
            candidate.release()
            return None, None

        if last_frame is None or (require_non_black and not has_non_black):
            candidate.release()
            return None, None

        h, w = last_frame.shape[:2]
        return candidate, (w, h)

    def connect(self) -> bool:
        with self._lock:
            self.disconnect()
            if sys.platform.startswith("win"):
                attempts = [
                    (cv2.CAP_DSHOW, True, True),
                    (cv2.CAP_MSMF, True, True),
                    (cv2.CAP_DSHOW, False, True),
                    (cv2.CAP_ANY, False, True),
                    (cv2.CAP_DSHOW, False, False),
                ]
            else:
                attempts = [(cv2.CAP_ANY, True, True), (cv2.CAP_ANY, False, False)]

            cap: cv2.VideoCapture | None = None
            for backend, apply_res, require_non_black in attempts:
                candidate, res = self._try_open_backend(backend, apply_res, require_non_black)
                if candidate is not None and res is not None:
                    cap = candidate
                    self._actual_resolution = res
                    self._backend_name = (
                        candidate.getBackendName()
                        if hasattr(candidate, "getBackendName")
                        else str(backend)
                    )
                    break

            if cap is None:
                self._connected = False
                logger.warning("Could not open webcam index %s", self.device_index)
                return False

            self._cap = cap
            self._connected = True
            self._consecutive_failures = 0
            logger.info(
                "Connected webcam index=%s backend=%s resolution=%sx%s",
                self.device_index,
                self._backend_name,
                self._actual_resolution[0],
                self._actual_resolution[1],
            )
            return True

    def disconnect(self) -> None:
        with self._lock:
            if self._cap is not None:
                try:
                    self._cap.release()
                except Exception as exc:
                    logger.debug("Error releasing VideoCapture: %s", exc)
                finally:
                    self._cap = None
            self._connected = False
            self._consecutive_failures = 0

    def is_connected(self) -> bool:
        with self._lock:
            return self._connected and self._cap is not None and self._cap.isOpened()

    def _read_bgr_frame(self) -> np.ndarray | None:
        with self._lock:
            if not self.is_connected() or self._cap is None:
                return None
            ret, frame = self._cap.read()
            if not ret or frame is None or frame.size == 0:
                self._consecutive_failures += 1
                if self._consecutive_failures >= self.max_consecutive_failures:
                    logger.error(
                        "Webcam index %s lost connection after %d failed reads.",
                        self.device_index,
                        self._consecutive_failures,
                    )
                    self.disconnect()
                return None
            self._consecutive_failures = 0
            h, w = frame.shape[:2]
            self._actual_resolution = (w, h)
            return frame

    def get_frame(self) -> np.ndarray | None:
        bgr = self._read_bgr_frame()
        if bgr is None:
            return None
        if self.mirror_preview:
            bgr = cv2.flip(bgr, 1)
        return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)

    def capture_photo(self, output_path: Path | None = None) -> np.ndarray:
        with self._lock:
            if not self.is_connected():
                raise CameraDisconnectedError("Camera chưa được kết nối hoặc đã mất kết nối.")
            # Flush 2 buffered frames so the still reflects the exact capture moment
            frame = None
            for _ in range(2):
                candidate = self._read_bgr_frame()
                if candidate is not None:
                    frame = candidate
            if frame is None:
                raise CameraDisconnectedError("Không thể đọc ảnh từ camera. Vui lòng kiểm tra kết nối USB/Wi-Fi.")

            if self.mirror_preview:
                frame = cv2.flip(frame, 1)
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

            if output_path is not None:
                output_path.parent.mkdir(parents=True, exist_ok=True)
                Image.fromarray(rgb).save(output_path, format="JPEG", quality=95, subsampling=0)
            return rgb

    def get_camera_info(self) -> CameraInfo:
        return CameraInfo(
            provider_type="webcam",
            name=f"Webcam / Điện thoại (Camera #{self.device_index})",
            device_id=str(self.device_index),
            resolution=self._actual_resolution,
            connected=self.is_connected(),
            details={"backend": self._backend_name, "mirror_preview": self.mirror_preview},
        )

    @staticmethod
    def list_available_devices(
        max_index: int = 5, active_index: int | None = None
    ) -> list[dict[str, Any]]:
        """Probe available OpenCV webcam indices without disturbing the active device."""
        devices: list[dict[str, Any]] = []
        backend = cv2.CAP_DSHOW if sys.platform.startswith("win") else cv2.CAP_ANY
        for idx in range(max_index):
            if active_index is not None and idx == active_index:
                devices.append({"index": idx, "label": f"Camera #{idx} (Đang kết nối)"})
                continue
            cap = cv2.VideoCapture(idx, backend)
            try:
                if cap is not None and cap.isOpened():
                    ret, frame = cap.read()
                    if ret and frame is not None:
                        h, w = frame.shape[:2]
                        devices.append({"index": idx, "label": f"Camera #{idx} ({w}x{h})"})
            except Exception as exc:
                logger.debug("Probe webcam %d failed: %s", idx, exc)
            finally:
                if cap is not None:
                    cap.release()
        return devices
