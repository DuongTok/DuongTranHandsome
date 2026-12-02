"""Factory to instantiate the configured CameraProvider."""

from __future__ import annotations

from app.camera.base import CameraError, CameraProvider
from app.camera.canon650d_provider import Canon650DProvider
from app.camera.mock_provider import MockCameraProvider
from app.camera.webcam_provider import WebcamCameraProvider
from app.core.config import CameraConfig


def create_camera_provider(camera_cfg: CameraConfig) -> CameraProvider:
    """Create a CameraProvider matching camera_cfg.provider_type."""
    ptype = camera_cfg.provider_type.strip().lower()
    if ptype == "webcam":
        return WebcamCameraProvider(
            device_index=camera_cfg.device_index,
            frame_width=camera_cfg.frame_width,
            frame_height=camera_cfg.frame_height,
            mirror_preview=camera_cfg.mirror_preview,
        )
    if ptype == "mock":
        return MockCameraProvider(
            width=camera_cfg.frame_width,
            height=camera_cfg.frame_height,
        )
    if ptype == "canon650d":
        return Canon650DProvider()
    raise CameraError(f"Không hỗ trợ loại camera: {camera_cfg.provider_type}")
