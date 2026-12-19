"""UI smoke test verifying Kiosk -> Capture (6) -> Pick 4 Photos -> Pick 1 of 4 Frames -> Result -> Kiosk."""

from __future__ import annotations

from pathlib import Path

from app.core.config import AppConfig, CameraConfig, CaptureConfig, SharingConfig
from app.imaging.template_loader import ensure_default_assets
from app.ui.controller import PhotoboothController
from app.ui.guest_window import GuestWindow


def test_full_kiosk_capture_frame_picker_and_qr_flow(qtbot, tmp_path: Path):
    ensure_default_assets(templates_dir=tmp_path / "templates", assets_dir=tmp_path / "assets")
    cfg = AppConfig(
        event_name="FINAL CANON UI TEST",
        event_folder="FINAL_UI_TEST",
        storage_root=str(tmp_path / "Photobooth"),
        templates_dir=str(tmp_path / "templates"),
        logo_path=str(tmp_path / "assets" / "logo_default.png"),
        camera=CameraConfig(provider_type="mock", frame_width=640, frame_height=480),
        capture=CaptureConfig(
            photo_count=6,
            initial_countdown_sec=1,
            interval_sec=1,
            allow_retake=True,
            select_frame_after_capture=True,
            auto_return_sec=15,
            sound_enabled=False,
        ),
        sharing=SharingConfig(mode="lan", port=0, manual_ip="192.168.1.99"),
    )
    cfg.validate()

    controller = PhotoboothController(cfg, config_path=tmp_path / "config.json")
    qtbot.addWidget(controller.guest_window)
    qtbot.addWidget(controller.admin_window)
    controller.show_windows()

    assert controller.guest_window.isVisible()
    assert controller.admin_window.isVisible()
    assert controller.guest_window.stack.currentIndex() == GuestWindow.PAGE_KIOSK
    assert controller.guest_window.kiosk_view.start_btn.isEnabled()

    # 1. Click circular shutter button to capture 6 photos
    controller.guest_window.kiosk_view.start_btn.click()
    assert controller.guest_window.stack.currentIndex() == GuestWindow.PAGE_CAPTURE

    # 2. Wait for 6-photo Capture to finish -> automatically enters Photo Picker screen!
    qtbot.waitUntil(
        lambda: controller.guest_window.stack.currentIndex() == GuestWindow.PAGE_PHOTO_SELECT,
        timeout=15000,
    )
    photo_view = controller.guest_window.photo_select_view
    assert len(photo_view._cards) == 6
    assert not photo_view.confirm_btn.isEnabled()

    # Pick 4 favorite photos (indices 0, 2, 3, 5)
    for idx in (0, 2, 3, 5):
        photo_view._cards[idx].click()
    assert photo_view.confirm_btn.isEnabled()
    photo_view.confirm_btn.click()

    # 3. Enters Frame Picker with all 4 Prom frames (2 vertical + 2 horizontal)
    assert controller.guest_window.stack.currentIndex() == GuestWindow.PAGE_FRAME_SELECT
    frame_view = controller.guest_window.frame_select_view
    assert len(frame_view._card_buttons) == 4
    assert frame_view.back_photos_btn.isVisible()

    # Pick horizontal 2x2 Disco frame (prom_night_4) and confirm to generate QR
    frame_view.select_template("prom_night_4")
    frame_view.confirm_btn.click()

    # 4. Wait until Finalize finishes and displays Result (Horizontal Photo + QR) screen
    qtbot.waitUntil(
        lambda: controller.guest_window.stack.currentIndex() == GuestWindow.PAGE_RESULT,
        timeout=10000,
    )
    assert "192.168.1.99" in controller.guest_window.result_view.url_label.text()
    assert not controller.guest_window.result_view.photo_preview_label.pixmap().isNull()
    assert not controller.guest_window.result_view.qr_image_label.pixmap().isNull()

    # Verify saved session metadata preserved all 6 original photos & recorded selected horizontal frame!
    sessions = list(controller.session_manager.iter_all_sessions())
    assert len(sessions) == 1
    assert sessions[0][0].template_id == "prom_night_4"
    assert len(sessions[0][0].original_photos) == 6

    # 5. Return cleanly to Kiosk
    controller.guest_window.result_view.done_btn.click()
    assert controller.guest_window.stack.currentIndex() == GuestWindow.PAGE_KIOSK
    assert controller.guest_window.kiosk_view.start_btn.isEnabled()

    controller.shutdown()
