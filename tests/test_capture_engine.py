"""TEST 2: Automated capture flow, 3s countdown, 5s interval, single-START lock, and error preservation."""

from __future__ import annotations

import threading
import time
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from app.camera.mock_provider import MockCameraProvider
from app.core.capture_engine import CaptureCallbacks, CaptureEngine
from app.core.config import AppConfig
from app.core.models import SessionStatus
from app.core.session_manager import SessionManager


def _make_config(tmp_path: Path) -> AppConfig:
    cfg = AppConfig(
        event_name="TEST_EVENT",
        event_folder="TEST_EVENT",
        storage_root=str(tmp_path / "Photobooth"),
    )
    cfg.validate()
    return cfg


def test_capture_4_photos_with_exact_countdown_and_interval(tmp_path: Path):
    cfg = _make_config(tmp_path)
    sm = SessionManager(cfg, base_dir=tmp_path)
    sleeps: list[float] = []
    engine = CaptureEngine(sm, sleep_fn=lambda s: sleeps.append(s))

    cam = MockCameraProvider(width=640, height=480)
    cam.connect()

    initial_ticks: list[tuple[int, int]] = []
    interval_ticks: list[tuple[int, int]] = []
    shutters: list[int] = []

    cb = CaptureCallbacks(
        on_countdown=lambda shot, total, sec: initial_ticks.append((shot, sec)),
        on_waiting_next=lambda shot, total, sec: interval_ticks.append((shot, sec)),
        on_shutter=lambda shot, total: shutters.append(shot),
    )

    res = engine.run_session(
        camera=cam,
        template_id="photostrip_classic",
        template_name="Classic",
        photo_count=4,
        initial_countdown_sec=3,
        interval_sec=5,
        callbacks=cb,
    )

    assert res.success is True
    assert len(res.photo_paths) == 4
    assert shutters == [1, 2, 3, 4]
    assert initial_ticks == [(1, 3), (1, 2), (1, 1)]
    # 3 intervals of 5 seconds each between shots 1->2, 2->3, 3->4
    assert len(interval_ticks) == 15
    assert interval_ticks[:5] == [(2, 5), (2, 4), (2, 3), (2, 2), (2, 1)]
    assert sum(sleeps) == pytest.approx(3 + 5 * 3)

    # Verify all 4 saved files are distinct (no unintended duplicates)
    arrays = [np.asarray(Image.open(p)) for p in res.photo_paths]
    for i in range(len(arrays)):
        for j in range(i + 1, len(arrays)):
            assert not np.array_equal(arrays[i], arrays[j])


def test_double_start_is_blocked(tmp_path: Path):
    cfg = _make_config(tmp_path)
    sm = SessionManager(cfg, base_dir=tmp_path)
    gate = threading.Event()
    entered = threading.Event()

    def controlled_sleep(_sec: float) -> None:
        entered.set()
        gate.wait(timeout=3.0)

    engine = CaptureEngine(sm, sleep_fn=controlled_sleep)
    cam = MockCameraProvider()
    cam.connect()

    t = threading.Thread(
        target=lambda: engine.run_session(
            camera=cam,
            template_id="t",
            template_name="T",
            photo_count=1,
            initial_countdown_sec=1,
            interval_sec=1,
        )
    )
    t.start()
    assert entered.wait(timeout=2.0)

    with pytest.raises(RuntimeError, match="đang diễn ra"):
        engine.run_session(camera=cam, template_id="t", template_name="T")

    gate.set()
    t.join(timeout=3.0)


def test_camera_disconnect_mid_session_preserves_captured_photos(tmp_path: Path):
    cfg = _make_config(tmp_path)
    sm = SessionManager(cfg, base_dir=tmp_path)
    engine = CaptureEngine(sm, sleep_fn=lambda _s: None)

    cam = MockCameraProvider(fail_after_shots=2)
    cam.connect()

    res = engine.run_session(
        camera=cam,
        template_id="photostrip_classic",
        template_name="Classic",
        photo_count=4,
        initial_countdown_sec=3,
        interval_sec=5,
    )

    assert res.success is False
    assert res.metadata.status == SessionStatus.PARTIAL_ERROR.value
    assert len(res.photo_paths) == 2
    for p in res.photo_paths:
        assert p.is_file()
    loaded = sm.load_metadata(res.session_dir)
    assert loaded is not None
    assert len(loaded.original_photos) == 2
