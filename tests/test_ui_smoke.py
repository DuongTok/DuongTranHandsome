"""UI smoke test verifying Kiosk -> Capture -> FrameSelect -> Public QR Result -> Kiosk."""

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
            photo_count=2,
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

    # 1. Click circular shutter button to capture 2 photos
    controller.guest_window.kiosk_view.start_btn.click()
    assert controller.guest_window.stack.currentIndex() == GuestWindow.PAGE_CAPTURE

    # 2. Wait for Capture to finish -> automatically enters Frame Picker screen!
    qtbot.waitUntil(
        lambda: controller.guest_window.stack.currentIndex() == GuestWindow.PAGE_FRAME_SELECT,
        timeout=10000,
    )
    frame_view = controller.guest_window.frame_select_view
    assert len(frame_view._card_buttons) >= 4

    # 3. Pick a different frame (grid_2x2_modern) and confirm to generate QR
    frame_view.select_template("grid_2x2_modern")
    frame_view.confirm_btn.click()

    # 4. Wait until Finalize finishes and displays Result + QR screen
    qtbot.waitUntil(
        lambda: controller.guest_window.stack.currentIndex() == GuestWindow.PAGE_RESULT,
        timeout=10000,
    )
    assert "192.168.1.99" in controller.guest_window.result_view.url_label.text()

    # Verify saved session metadata recorded the guest-selected frame!
    sessions = list(controller.session_manager.iter_all_sessions())
    assert len(sessions) == 1
    assert sessions[0][0].template_id == "grid_2x2_modern"

    # 5. Return cleanly to Kiosk
    controller.guest_window.result_view.done_btn.click()
    assert controller.guest_window.stack.currentIndex() == GuestWindow.PAGE_KIOSK
    assert controller.guest_window.kiosk_view.start_btn.isEnabled()

    controller.shutdown()
