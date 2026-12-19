"""Factory to instantiate the configured CameraProvider (Canon DSLR production, Mock for tests)."""

from __future__ import annotations

from app.camera.base import CameraError, CameraProvider
from app.camera.canon_provider import CanonDSLRProvider
from app.camera.mock_provider import MockCameraProvider
from app.core.config import CameraConfig


def create_camera_provider(camera_cfg: CameraConfig) -> CameraProvider:
    """Create a CameraProvider matching camera_cfg.provider_type."""
    ptype = camera_cfg.provider_type.strip().lower()
    if ptype in ("canon", "canon650d"):
        return CanonDSLRProvider(
            digicam_url=camera_cfg.digicam_url,
            digicam_exe_dir=camera_cfg.digicam_exe_dir,
            live_view_enabled=camera_cfg.live_view_enabled,
            use_autofocus=camera_cfg.use_autofocus,
            capture_timeout_sec=camera_cfg.capture_timeout_sec,
            mirror_preview=camera_cfg.mirror_preview,
        )
    if ptype == "mock":
        return MockCameraProvider(
            width=camera_cfg.frame_width,
            height=camera_cfg.frame_height,
        )
    raise CameraError(f"Không hỗ trợ loại camera: {camera_cfg.provider_type}")
