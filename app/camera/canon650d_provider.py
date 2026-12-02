"""Stage-2 placeholder provider for Canon EOS 650D (UI & architecture ready, hardware backend pending)."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from app.camera.base import CameraError, CameraProvider
from app.core.models import CameraInfo


class Canon650DProvider(CameraProvider):
    """Stub CameraProvider for Canon EOS 650D (Stage 2).

    Intentionally does NOT emulate DSLR capture with webcam frames.
    Hardware USB control (EDSDK / digiCamControl) will be implemented in Stage 2.
    """

    NOT_IMPLEMENTED_MSG = (
        "Kết nối máy ảnh Canon EOS 650D thuộc Giai đoạn 2 (hiện mới có giao diện chờ, "
        "chưa tích hợp điều khiển phần cứng)."
    )

    def __init__(self, port_label: str = "USB Mini-B") -> None:
        self.port_label = port_label
        self._connected = False

    def connect(self) -> bool:
        self._connected = False
        return False

    def disconnect(self) -> None:
        self._connected = False

    def is_connected(self) -> bool:
        return False

    def get_frame(self) -> np.ndarray | None:
        return None

    def capture_photo(self, output_path: Path | None = None) -> np.ndarray:
        raise CameraError(self.NOT_IMPLEMENTED_MSG)

    def get_camera_info(self) -> CameraInfo:
        return CameraInfo(
            provider_type="canon650d",
            name="Canon EOS 650D (Giai đoạn 2 - Chờ tích hợp)",
            device_id=self.port_label,
            resolution=(0, 0),
            connected=False,
            details={"stage": 2, "implemented": False},
        )
