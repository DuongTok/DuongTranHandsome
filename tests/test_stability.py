"""TEST 5: Stability across 25 consecutive sessions with live Waitress HTTP server."""

from __future__ import annotations

import urllib.request
from pathlib import Path

from app.camera.mock_provider import MockCameraProvider
from app.core.capture_engine import CaptureEngine
from app.core.config import AppConfig, SharingConfig
from app.core.models import SessionStatus
from app.core.session_manager import SessionManager
from app.imaging.compositor import PhotoCompositor
from app.imaging.template_loader import discover_templates
from app.sharing.lan_server import LanShareProvider
from app.sharing.qr_generator import generate_qr_code


def test_stability_25_consecutive_sessions(tmp_path: Path):
    cfg = AppConfig(
        event_name="STABILITY_2026",
        event_folder="STABILITY_2026",
        storage_root=str(tmp_path / "Photobooth"),
        sharing=SharingConfig(mode="lan", port=0, manual_ip="192.168.10.25"),
    )
    # Note: manual_ip above is blanked for QR generation test below; let's bind Waitress on ephemeral port
    cfg.sharing.manual_ip = "192.168.10.25"

    sm = SessionManager(cfg, base_dir=tmp_path)
    templates = discover_templates(tmp_path / "templates")
    tpl = templates["grid_2x2_modern"]
    compositor = PhotoCompositor()
    engine = CaptureEngine(sm, sleep_fn=lambda _s: None)

    cam = MockCameraProvider(width=800, height=600)
    cam.connect()

    share = LanShareProvider(sm, cfg.sharing)
    share.start()

    try:
        tokens: set[str] = set()
        session_dirs: list[Path] = []

        for idx in range(1, 26):
            res = engine.run_session(
                camera=cam,
                template_id=tpl.template_id,
                template_name=tpl.name,
                photo_count=4,
                initial_countdown_sec=1,
                interval_sec=1,
            )
            assert res.success is True
            assert res.metadata.session_id == f"session_{idx:03d}"

            final_path = res.session_dir / "final_photo.jpg"
            compositor.compose(res.photo_paths, tpl, final_path, cfg.event_name, "2026-12-01")
            share_url = share.build_session_url(res.metadata, res.session_dir)
            qr_path = res.session_dir / "qrcode.png"
            generate_qr_code(share_url, qr_path)

            res.metadata.final_photo = final_path.name
            res.metadata.qr_code_path = qr_path.name
            res.metadata.share_url = share_url
            res.metadata.status = SessionStatus.COMPLETED.value
            sm.save_metadata(res.session_dir, res.metadata)

            assert res.metadata.token not in tokens
            tokens.add(res.metadata.token)
            session_dirs.append(res.session_dir)

            # Verify live Waitress server serves this exact session over real localhost socket
            local_check_url = f"http://127.0.0.1:{share.port}/s/{res.metadata.token}"
            with urllib.request.urlopen(local_check_url, timeout=3) as resp:
                html_txt = resp.read().decode("utf-8")
                assert res.metadata.session_id in html_txt

        # Verify zero overwrites across all 25 directories
        assert len(set(session_dirs)) == 25
        for sdir in session_dirs:
            for n in range(1, 5):
                assert (sdir / f"original_{n:02d}.jpg").is_file()
            assert (sdir / "final_photo.jpg").is_file()
            assert (sdir / "qrcode.png").is_file()
            assert (sdir / "metadata.json").is_file()
    finally:
        share.stop()
