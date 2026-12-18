"""Tests for the remaining fixes: busy port, non-ASCII token, slot filling, auto date, retake lock, token index."""

from __future__ import annotations

import socket
from datetime import date
from pathlib import Path

from PIL import Image

from app.camera.mock_provider import MockCameraProvider
from app.core.capture_engine import CaptureEngine
from app.core.config import AppConfig, SharingConfig
from app.core.models import PhotoSlot, SessionStatus
from app.core.session_manager import SessionManager
from app.imaging.compositor import _pair_photos_with_slots
from app.imaging.template_loader import discover_templates
from app.sharing.lan_server import LanShareProvider


def _cfg(tmp_path: Path, port: int = 0) -> AppConfig:
    return AppConfig(
        event_name="FIX_EVENT",
        event_folder="FIX_EVENT",
        storage_root=str(tmp_path / "Photobooth"),
        sharing=SharingConfig(mode="lan", port=port, manual_ip="192.168.1.50"),
    )


def _session(sm: SessionManager, photo_count: int = 2):
    cam = MockCameraProvider(width=320, height=240)
    cam.connect()
    res = CaptureEngine(sm, sleep_fn=lambda _s: None).run_session(
        camera=cam,
        template_id="t",
        template_name="t",
        photo_count=photo_count,
        initial_countdown_sec=1,
        interval_sec=1,
    )
    assert res.success
    res.metadata.status = SessionStatus.COMPLETED.value
    sm.save_metadata(res.session_dir, res.metadata)
    return res


def test_busy_port_falls_back_instead_of_crashing(tmp_path: Path):
    blocker = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    blocker.bind(("0.0.0.0", 0))
    blocker.listen(1)
    busy = blocker.getsockname()[1]
    try:
        cfg = _cfg(tmp_path)
        cfg.sharing.port = busy  # bypass validate(): we want this exact busy port
        share = LanShareProvider(SessionManager(cfg, base_dir=tmp_path), cfg.sharing)
        share.start()
        try:
            assert share._running
            assert share._bound_port != busy
        finally:
            share.stop()
    finally:
        blocker.close()


def test_non_ascii_token_returns_404_not_500(tmp_path: Path):
    cfg = _cfg(tmp_path)
    sm = SessionManager(cfg, base_dir=tmp_path)
    _session(sm)
    client = LanShareProvider(sm, cfg.sharing).test_client
    assert client.get("/s/ảnh-của-tôi-123").status_code == 404


def test_frame_slots_are_always_filled(tmp_path: Path):
    tpl = next(iter(discover_templates(tmp_path / "templates").values()))
    photos = [tmp_path / f"p{i}.jpg" for i in range(4)]

    tpl.slots = [PhotoSlot(x=i * 10, y=0, width=10, height=10) for i in range(6)]
    pairs = _pair_photos_with_slots(photos, tpl)
    assert len(pairs) == 6  # no empty transparent holes
    assert [p for p, _ in pairs] == photos + photos[:2]

    tpl.slots = tpl.slots[:3]
    pairs = _pair_photos_with_slots(photos, tpl)
    assert [p for p, _ in pairs] == photos[:3]  # never placed outside the frame's holes


def test_empty_event_date_means_today(tmp_path: Path):
    cfg = AppConfig.from_dict({"event_date": ""})
    assert cfg.event_date == ""
    assert cfg.effective_event_date() == date.today().isoformat()
    cfg.event_date = "18/12/2026"
    assert cfg.effective_event_date() == "18/12/2026"

    path = tmp_path / "config.json"
    AppConfig().save(path)
    assert AppConfig.load(path).event_date == ""  # no fixed date gets persisted


def test_retaken_session_link_is_locked_but_photos_kept(tmp_path: Path):
    cfg = _cfg(tmp_path)
    sm = SessionManager(cfg, base_dir=tmp_path)
    res = _session(sm)
    client = LanShareProvider(sm, cfg.sharing).test_client
    token = res.metadata.token

    assert client.get(f"/s/{token}").status_code == 200
    sm.mark_retaken(res.session_dir)

    for url in (f"/s/{token}", f"/s/{token}/final", f"/s/{token}/original/original_01.jpg"):
        resp = client.get(url)
        assert resp.status_code == 410
        assert "mã QR mới" in resp.data.decode("utf-8")
    assert (res.session_dir / "original_01.jpg").is_file()
    with Image.open(res.session_dir / "original_01.jpg") as img:
        assert img.size == (320, 240)


def test_token_index_fast_path_and_restart_rescan(tmp_path: Path):
    cfg = _cfg(tmp_path)
    sm = SessionManager(cfg, base_dir=tmp_path)
    a = _session(sm)
    b = _session(sm)

    calls = {"n": 0}
    original = sm.iter_all_sessions

    def counting():
        calls["n"] += 1
        return original()

    sm.iter_all_sessions = counting  # type: ignore[method-assign]
    assert sm.find_by_token(b.metadata.token)[1] == b.session_dir
    assert calls["n"] == 0  # served from the in-memory index, no full scan

    # After an app restart the index is empty: one rescan, then indexed again.
    sm2 = SessionManager(cfg, base_dir=tmp_path)
    assert sm2.find_by_token(a.metadata.token)[1] == a.session_dir
    assert a.metadata.token in sm2._token_index
    assert sm2.find_by_token("khong-ton-tai-123") is None
