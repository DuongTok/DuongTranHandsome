"""UI smoke tests verifying separate GuestWindow, AdminWindow, and Canon 650D UI placeholder."""

from __future__ import annotations

from pathlib import Path

from app.core.config import AppConfig, CameraConfig, CaptureConfig, SharingConfig
from app.imaging.template_loader import ensure_default_assets
from app.ui.controller import PhotoboothController
from app.ui.guest_window import GuestWindow


def test_dual_window_guest_and_admin_flow(qtbot, tmp_path: Path):
    ensure_default_assets(templates_dir=tmp_path / "templates", assets_dir=tmp_path / "assets")
    cfg = AppConfig(
        event_name="UI SMOKE TEST",
        event_folder="UI_SMOKE_TEST",
        storage_root=str(tmp_path / "Photobooth"),
        templates_dir=str(tmp_path / "templates"),
        logo_path=str(tmp_path / "assets" / "logo_default.png"),
        camera=CameraConfig(provider_type="mock", frame_width=640, frame_height=480),
        capture=CaptureConfig(
            photo_count=2,
            initial_countdown_sec=1,
            interval_sec=1,
            allow_retake=True,
            auto_return_sec=10,
            sound_enabled=False,
        ),
        sharing=SharingConfig(port=0, manual_ip="192.168.1.99"),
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

    # Trigger capture from Guest Window START button
    controller.guest_window.kiosk_view.start_btn.click()
    assert controller.guest_window.stack.currentIndex() == GuestWindow.PAGE_CAPTURE
    assert not controller.guest_window.kiosk_view.start_btn.isEnabled()

    # Wait until pipeline finishes and transitions to Result QR screen
    qtbot.waitUntil(
        lambda: controller.guest_window.stack.currentIndex() == GuestWindow.PAGE_RESULT,
        timeout=10000,
    )
    assert controller.guest_window.result_view.retake_btn.isVisible()
    assert "192.168.1.99" in controller.guest_window.result_view.url_label.text()

    # Return cleanly to Kiosk
    controller.guest_window.result_view.done_btn.click()
    assert controller.guest_window.stack.currentIndex() == GuestWindow.PAGE_KIOSK
    assert controller.guest_window.kiosk_view.start_btn.isEnabled()

    # Verify Canon 650D placeholder UI in Admin switches cleanly without crashing
    canon_idx = controller.admin_view.provider_combo.findData("canon650d")
    assert canon_idx >= 0
    controller.admin_view.provider_combo.setCurrentIndex(canon_idx)
    assert controller.admin_view.cam_detail_stack.currentIndex() == 1
    controller.admin_view._apply_camera()
    assert not controller.guest_window.kiosk_view.start_btn.isEnabled()

    # Switch back to Mock camera cleanly
    mock_idx = controller.admin_view.provider_combo.findData("mock")
    controller.admin_view.provider_combo.setCurrentIndex(mock_idx)
    controller.admin_view._apply_camera()
    assert controller.guest_window.kiosk_view.start_btn.isEnabled()

    controller.shutdown()
