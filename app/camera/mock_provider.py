"""Mock camera provider for automated tests and hardware-free verification."""

from __future__ import annotations

import threading
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from app.camera.base import CameraDisconnectedError, CameraProvider
from app.core.models import CameraInfo


class MockCameraProvider(CameraProvider):
    """Generates live preview frames and distinct still photos without physical hardware."""

    def __init__(
        self,
        width: int = 1280,
        height: int = 720,
        fail_after_shots: int | None = None,
    ) -> None:
        self.width = width
        self.height = height
        self.fail_after_shots = fail_after_shots
        self._connected = False
        self._lock = threading.Lock()
        self._frame_seq = 0
        self._shot_seq = 0
        self._palette = [
            (28, 78, 128),
            (16, 122, 139),
            (72, 61, 139),
            (180, 83, 9),
            (21, 128, 61),
            (159, 18, 57),
        ]

    def connect(self) -> bool:
        with self._lock:
            self._connected = True
            return True

    def disconnect(self) -> None:
        with self._lock:
            self._connected = False

    def is_connected(self) -> bool:
        with self._lock:
            return self._connected

    def simulate_disconnect(self) -> None:
        """Simulate sudden cable/Wi-Fi loss during testing."""
        self.disconnect()

    def _render_synthetic_frame(self, label: str, accent_idx: int, marker_x: int) -> np.ndarray:
        bg = self._palette[accent_idx % len(self._palette)]
        img = Image.new("RGB", (self.width, self.height), bg)
        draw = ImageDraw.Draw(img)

        # Subtle grid & framing silhouette
        for x in range(0, self.width, 80):
            draw.line([(x, 0), (x, self.height)], fill=(255, 255, 255, 30), width=1)
        cx, cy = self.width // 2, self.height // 2
        draw.ellipse([cx - 110, cy - 170, cx + 110, cy + 50], outline=(255, 255, 255), width=5)
        draw.rounded_rectangle(
            [cx - 170, cy + 60, cx + 170, self.height - 40],
            radius=60,
            outline=(255, 255, 255),
            width=5,
        )
        # Moving marker guarantees pixel differences between consecutive shots/frames
        draw.ellipse([marker_x, 40, marker_x + 44, 84], fill=(250, 204, 21))

        font = ImageFont.load_default()
        draw.rectangle([28, 28, 560, 120], fill=(11, 25, 44))
        draw.text((44, 46), label, fill=(255, 255, 255), font=font)
        draw.text(
            (44, 78),
            f"TIME: {time.strftime('%H:%M:%S')} | MONO: {time.monotonic_ns() % 1_000_000}",
            fill=(125, 211, 252),
            font=font,
        )
        return np.asarray(img, dtype=np.uint8)

    def get_frame(self) -> np.ndarray | None:
        with self._lock:
            if not self._connected:
                return None
            self._frame_seq += 1
            marker_x = 60 + ((self._frame_seq * 18) % max(100, self.width - 140))
            return self._render_synthetic_frame(
                f"MOCK LIVE VIEW #{self._frame_seq}",
                self._frame_seq // 15,
                marker_x,
            )

    def capture_photo(self, output_path: Path | None = None) -> np.ndarray:
        with self._lock:
            if not self._connected:
                raise CameraDisconnectedError("Mock camera đã ngắt kết nối.")
            if self.fail_after_shots is not None and self._shot_seq >= self.fail_after_shots:
                self._connected = False
                raise CameraDisconnectedError(
                    f"Giả lập mất kết nối ở ảnh số {self._shot_seq + 1}."
                )
            self._shot_seq += 1
            marker_x = 80 + ((self._shot_seq * 173) % max(100, self.width - 160))
            rgb = self._render_synthetic_frame(
                f"MOCK CAPTURE SHOT #{self._shot_seq}",
                self._shot_seq,
                marker_x,
            )
            if output_path is not None:
                output_path.parent.mkdir(parents=True, exist_ok=True)
                Image.fromarray(rgb).save(output_path, format="JPEG", quality=95)
            return rgb

    def get_camera_info(self) -> CameraInfo:
        return CameraInfo(
            provider_type="mock",
            name="Mock Camera (Chế độ kiểm thử)",
            device_id="mock-0",
            resolution=(self.width, self.height),
            connected=self.is_connected(),
            details={"shot_count": self._shot_seq},
        )
