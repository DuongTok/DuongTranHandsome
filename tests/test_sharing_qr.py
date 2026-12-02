"""TEST 4: Unique QR per session, LAN IP URL (never localhost), isolation, and download routes."""

from __future__ import annotations

import filecmp
from pathlib import Path

from PIL import Image

from app.camera.mock_provider import MockCameraProvider
from app.core.capture_engine import CaptureEngine
from app.core.config import AppConfig, SharingConfig
from app.core.models import SessionStatus
from app.core.session_manager import SessionManager
from app.imaging.compositor import PhotoCompositor
from app.imaging.template_loader import discover_templates
from app.sharing.lan_server import LanShareProvider
from app.sharing.qr_generator import generate_qr_code


def _create_completed_session(
    sm: SessionManager,
    cam: MockCameraProvider,
    share: LanShareProvider,
    tpl,
    compositor: PhotoCompositor,
):
    engine = CaptureEngine(sm, sleep_fn=lambda _s: None)
    res = engine.run_session(
        camera=cam,
        template_id=tpl.template_id,
        template_name=tpl.name,
        photo_count=4,
        initial_countdown_sec=1,
        interval_sec=1,
    )
    assert res.success
    final_path = res.session_dir / "final_photo.jpg"
    compositor.compose(res.photo_paths, tpl, final_path, "QR Test", "2026-12-01")
    url = share.build_session_url(res.metadata, res.session_dir)
    qr_path = res.session_dir / "qrcode.png"
    generate_qr_code(url, qr_path)
    res.metadata.final_photo = final_path.name
    res.metadata.qr_code_path = qr_path.name
    res.metadata.share_url = url
    res.metadata.status = SessionStatus.COMPLETED.value
    sm.save_metadata(res.session_dir, res.metadata)
    return res.metadata, res.session_dir


def test_unique_qr_and_strict_session_isolation(tmp_path: Path):
    cfg = AppConfig(
        event_name="QR_EVENT",
        event_folder="QR_EVENT",
        storage_root=str(tmp_path / "Photobooth"),
        sharing=SharingConfig(port=0, manual_ip="192.168.1.50"),
    )
    sm = SessionManager(cfg, base_dir=tmp_path)
    templates = discover_templates(tmp_path / "templates")
    tpl = templates["photostrip_classic"]
    compositor = PhotoCompositor()

    cam = MockCameraProvider(width=640, height=480)
    cam.connect()
    share = LanShareProvider(sm, cfg.sharing)

    meta_a, dir_a = _create_completed_session(sm, cam, share, tpl, compositor)
    meta_b, dir_b = _create_completed_session(sm, cam, share, tpl, compositor)

    # Unique tokens, URLs, and QR files; never localhost
    assert meta_a.token != meta_b.token
    assert meta_a.share_url != meta_b.share_url
    assert "localhost" not in meta_a.share_url
    assert "127.0.0.1" not in meta_a.share_url
    assert "192.168.1.50" in meta_a.share_url
    assert not filecmp.cmp(dir_a / "qrcode.png", dir_b / "qrcode.png", shallow=False)

    with Image.open(dir_a / "qrcode.png") as qr_img:
        assert qr_img.format == "PNG"

    client = share.test_client
    # Directory listing disabled
    assert client.get("/").status_code == 403
    assert client.get("/s/nonexistent-token-123").status_code == 404

    # Session A HTML page shows only Session A
    resp_a = client.get(f"/s/{meta_a.token}")
    assert resp_a.status_code == 200
    body_a = resp_a.data.decode("utf-8")
    assert meta_a.session_id in body_a
    assert meta_b.session_id not in body_a
    assert "DOWNLOAD PHOTO" in body_a

    # Final and original downloads work for Session A
    dl_final = client.get(f"/s/{meta_a.token}/final?download=1")
    assert dl_final.status_code == 200
    assert dl_final.data == (dir_a / "final_photo.jpg").read_bytes()

    dl_orig = client.get(f"/s/{meta_a.token}/original/original_01.jpg?download=1")
    assert dl_orig.status_code == 200
    assert dl_orig.data == (dir_a / "original_01.jpg").read_bytes()

    # Path traversal or invalid filename rejected
    assert client.get(f"/s/{meta_a.token}/original/../metadata.json").status_code == 404
    assert client.get(f"/s/{meta_a.token}/original/metadata.json").status_code == 404
