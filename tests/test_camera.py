"""TEST 1: CameraProvider contract, switching, Live View frames, and disconnect handling."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from app.camera.base import CameraDisconnectedError, CameraError
from app.camera.canon650d_provider import Canon650DProvider
from app.camera.factory import create_camera_provider
from app.camera.mock_provider import MockCameraProvider
from app.camera.webcam_provider import WebcamCameraProvider
from app.core.config import CameraConfig


def test_mock_camera_connect_live_view_and_capture(tmp_path: Path):
    cam = MockCameraProvider(width=800, height=600)
    assert not cam.is_connected()
    assert cam.get_frame() is None

    assert cam.connect() is True
    assert cam.is_connected()

    frame1 = cam.get_frame()
    frame2 = cam.get_frame()
    assert isinstance(frame1, np.ndarray)
    assert frame1.shape == (600, 800, 3)
    assert frame1.dtype == np.uint8
    assert not np.array_equal(frame1, frame2)

    out = tmp_path / "shot.jpg"
    captured = cam.capture_photo(out)
    assert captured.shape == (600, 800, 3)
    assert out.is_file() and out.stat().st_size > 1000

    info = cam.get_camera_info()
    assert info.provider_type == "mock"
    assert info.connected is True
    assert info.resolution == (800, 600)


def test_camera_disconnect_raises_clear_error(tmp_path: Path):
    cam = MockCameraProvider()
    cam.connect()
    cam.simulate_disconnect()
    assert not cam.is_connected()
    assert cam.get_frame() is None

    with pytest.raises(CameraDisconnectedError):
        cam.capture_photo(tmp_path / "should_fail.jpg")


def test_camera_factory_switches_providers():
    mock_cam = create_camera_provider(CameraConfig(provider_type="mock"))
    assert isinstance(mock_cam, MockCameraProvider)

    webcam_cam = create_camera_provider(CameraConfig(provider_type="webcam", device_index=1))
    assert isinstance(webcam_cam, WebcamCameraProvider)
    assert webcam_cam.device_index == 1

    canon_cam = create_camera_provider(CameraConfig(provider_type="canon650d"))
    assert isinstance(canon_cam, Canon650DProvider)
    assert canon_cam.connect() is False
    assert canon_cam.is_connected() is False
    with pytest.raises(CameraError, match="Giai đoạn 2"):
        canon_cam.capture_photo()

    with pytest.raises(CameraError):
        create_camera_provider(CameraConfig(provider_type="unknown_camera"))
