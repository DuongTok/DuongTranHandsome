"""Tests for CameraProvider, CanonDSLRProvider (via mock digiCamControl HTTP server), and MockCamera."""

from __future__ import annotations

import io
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from app.camera.base import CameraDisconnectedError, CameraError
from app.camera.canon_provider import CanonDSLRProvider
from app.camera.factory import create_camera_provider
from app.camera.mock_provider import MockCameraProvider
from app.core.config import CameraConfig


def _make_jpeg_bytes(w: int, h: int, color: tuple[int, int, int]) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (w, h), color).save(buf, format="JPEG", quality=90)
    return buf.getvalue()


class _FakeDigiCamHandler(BaseHTTPRequestHandler):
    shot_counter = 0
    capture_paths: list[str] = []

    def log_message(self, format, *args):  # noqa: A002
        return

    def do_GET(self):
        if "slc=get&param1=camera" in self.path:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"Canon EOS 70D")
        elif "CMD=LiveViewWnd_Show" in self.path or "CMD=LiveViewWnd_Hide" in self.path:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"OK")
        elif self.path.startswith("/liveview.jpg"):
            self.send_response(200)
            self.send_header("Content-Type", "image/jpeg")
            self.end_headers()
            self.wfile.write(_make_jpeg_bytes(640, 426, (40, 90, 160)))
        elif "slc=set&param1=session." in self.path:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"OK")
        elif "slc=get&param1=session." in self.path:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"")
        elif "CMD=Capture" in self.path:
            type(self).capture_paths.append(self.path)
            type(self).shot_counter += 1
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"OK")
        elif "slc=get&param1=lastcaptured" in self.path:
            self.send_response(200)
            self.end_headers()
            name = f"IMG_{type(self).shot_counter:04d}.JPG" if type(self).shot_counter > 0 else "-"
            self.wfile.write(name.encode("utf-8"))
        elif self.path.startswith("/image/"):
            self.send_response(200)
            self.send_header("Content-Type", "image/jpeg")
            self.end_headers()
            c = (20 * type(self).shot_counter % 255, 140, 200)
            self.wfile.write(_make_jpeg_bytes(1800, 1200, c))
        else:
            self.send_response(404)
            self.end_headers()


def test_canon_provider_webserver_live_view_and_capture(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("app.camera.canon_provider.find_digicamcontrol_dir", lambda *_a, **_kw: None)
    _FakeDigiCamHandler.shot_counter = 0
    _FakeDigiCamHandler.capture_paths = []
    server = HTTPServer(("127.0.0.1", 0), _FakeDigiCamHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        cam = CanonDSLRProvider(
            digicam_url=f"http://127.0.0.1:{port}",
            digicam_exe_dir=str(tmp_path),  # Force pure HTTP capture path
            live_view_enabled=True,
            capture_timeout_sec=5,
        )
        assert cam.use_autofocus is False
        assert cam.connect() is True
        assert cam.is_connected() is True
        info = cam.get_camera_info()
        assert info.name == "Canon EOS 70D"
        assert info.provider_type == "canon"

        lv = cam.get_frame()
        assert isinstance(lv, np.ndarray)
        assert lv.shape == (426, 640, 3)

        out = tmp_path / "canon_shot.jpg"
        photo = cam.capture_photo(out)
        assert photo.shape == (1200, 1800, 3)
        assert out.is_file() and out.stat().st_size > 10_000
        assert any("CMD=CaptureNoAf" in p for p in _FakeDigiCamHandler.capture_paths)

        cam.disconnect()
        assert cam.is_connected() is False
    finally:
        server.shutdown()
        server.server_close()


def test_canon_provider_unplugged_returns_false(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("app.camera.canon_provider.find_digicamcontrol_dir", lambda *_a, **_kw: None)
    cam = CanonDSLRProvider(digicam_url="http://127.0.0.1:59999", digicam_exe_dir=str(tmp_path))
    assert cam.connect() is False
    assert not cam.is_connected()
    with pytest.raises(CameraDisconnectedError):
        cam.capture_photo(tmp_path / "fail.jpg")


def test_camera_factory():
    canon = create_camera_provider(CameraConfig(provider_type="canon"))
    assert isinstance(canon, CanonDSLRProvider)

    mock = create_camera_provider(CameraConfig(provider_type="mock"))
    assert isinstance(mock, MockCameraProvider)

    with pytest.raises(CameraError):
        create_camera_provider(CameraConfig(provider_type="invalid"))
