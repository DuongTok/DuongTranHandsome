"""Unified controller coordinating GuestWindow, AdminWindow, Camera, and Sharing."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QMessageBox

from app.camera.base import CameraProvider
from app.camera.canon650d_provider import Canon650DProvider
from app.camera.factory import create_camera_provider
from app.core.capture_engine import CaptureEngine
from app.core.config import AppConfig
from app.core.logger import get_logger
from app.core.models import SessionMetadata
from app.core.session_manager import SessionManager
from app.core.sound import SoundManager
from app.imaging.compositor import PhotoCompositor
from app.imaging.template_loader import discover_templates
from app.sharing.lan_server import LanShareProvider
from app.ui.admin_view import AdminView, AdminWindow
from app.ui.guest_window import GuestWindow
from app.ui.theme import build_stylesheet
from app.ui.workers import LiveViewWorker, SessionPipelineWorker

logger = get_logger("ui.controller")


class PhotoboothController(QObject):
    """Runs ONE unified application with two separate windows (Guest + Admin)."""

    def __init__(self, config: AppConfig, config_path: Path | None = None, parent=None) -> None:
        super().__init__(parent)
        self.config = config
        self.config_path = config_path
        self.templates = discover_templates(config.resolve_path(config.templates_dir))
        self.session_manager = SessionManager(config)
        self.capture_engine = CaptureEngine(self.session_manager)
        self.compositor = PhotoCompositor()
        self.sound = SoundManager()
        self.sound.enabled = config.capture.sound_enabled

        self.share_provider = LanShareProvider(self.session_manager, config.sharing)
        self.share_provider.start()

        self.camera: CameraProvider | None = None
        self._pipeline_worker: SessionPipelineWorker | None = None
        self._shutting_down = False

        # Separate Guest Window and Admin Window
        self.guest_window = GuestWindow()
        self.admin_view = AdminView(
            config=self.config,
            templates=self.templates,
            session_manager=self.session_manager,
            share_provider=self.share_provider,
            config_path=self.config_path,
        )
        self.admin_window = AdminWindow(self.admin_view)

        self.live_worker = LiveViewWorker(parent=self)
        self.live_worker.frame_ready.connect(self._on_live_frame)
        self.live_worker.connection_lost.connect(self._on_camera_lost)

        self._wire_signals()
        self._apply_theme_and_config()
        self._connect_camera()
        self.live_worker.start()

    def show_windows(self) -> None:
        screens = QGuiApplication.screens()
        self.admin_window.show()
        if len(screens) >= 2:
            # Automatically place Guest Window on the 2nd display if available
            self._move_guest_to_screen2()
        else:
            self.guest_window.show()
        if self.config.ui.fullscreen:
            self.guest_window.set_fullscreen(True)

    def _wire_signals(self) -> None:
        self.guest_window.start_requested.connect(self.start_capture_session)
        self.guest_window.done_requested.connect(self._return_to_kiosk)
        self.guest_window.retake_requested.connect(self._handle_retake)
        self.guest_window.admin_focus_requested.connect(self._focus_admin_window)
        self.guest_window.visibility_changed.connect(self._on_guest_visibility_changed)

        self.admin_view.config_saved.connect(self._on_config_updated)
        self.admin_view.camera_reconnect_requested.connect(self._on_camera_reconnect)
        self.admin_view.show_guest_requested.connect(self._focus_guest_window)
        self.admin_view.toggle_guest_fullscreen_requested.connect(self.guest_window.toggle_fullscreen)
        self.admin_view.move_guest_screen2_requested.connect(self._move_guest_to_screen2)
        self.admin_view.reset_guest_kiosk_requested.connect(self._admin_reset_guest)

        self.admin_window.closing.connect(self.shutdown)

    def _apply_theme_and_config(self) -> None:
        sheet = build_stylesheet(self.config.ui.primary_dark, self.config.ui.accent_color)
        self.guest_window.setStyleSheet(sheet)
        self.admin_window.setStyleSheet(sheet)
        self.sound.enabled = self.config.capture.sound_enabled
        tpl = self._get_active_template()
        self.guest_window.kiosk_view.apply_config(self.config, tpl.name)

    def _get_active_template(self):
        self.templates = discover_templates(self.config.resolve_path(self.config.templates_dir))
        if self.config.active_template_id in self.templates:
            return self.templates[self.config.active_template_id]
        return next(iter(self.templates.values()))

    def _connect_camera(self) -> None:
        if self.camera is not None:
            self.live_worker.set_camera(None)
            self.camera.disconnect()

        try:
            self.camera = create_camera_provider(self.config.camera)
            ok = self.camera.connect()
        except Exception as exc:
            logger.error("Failed to create/connect camera: %s", exc)
            ok = False

        if ok and self.camera is not None:
            info = self.camera.get_camera_info()
            self.live_worker.set_camera(self.camera)
            self.guest_window.kiosk_view.set_camera_connected(True, info.name)
            self.admin_view.update_camera_status(
                f"Đã kết nối: {info.name} ({info.resolution[0]}x{info.resolution[1]})"
            )
        elif isinstance(self.camera, Canon650DProvider):
            self.live_worker.set_camera(None)
            self.guest_window.kiosk_view.set_camera_connected(False)
            self.admin_view.clear_live_preview(
                "Canon EOS 650D đang ở giao diện chờ (Giai đoạn 2).\n"
                "Hãy chọn Điện thoại / Webcam hoặc Mock Camera để chụp ngay."
            )
            self.admin_view.update_camera_status(Canon650DProvider.NOT_IMPLEMENTED_MSG)
        else:
            self.live_worker.set_camera(None)
            self.guest_window.kiosk_view.set_camera_connected(False)
            self.admin_view.clear_live_preview("Không có tín hiệu camera")
            self.admin_view.update_camera_status(
                "Không thể kết nối camera. Hãy kiểm tra dây USB / Camo / DroidCam hoặc chọn Mock Camera."
            )

    def _on_live_frame(self, qimg) -> None:
        if self.guest_window.isVisible():
            self.guest_window.update_live_frame(qimg)
        if self.admin_window.isVisible():
            self.admin_view.update_frame(qimg)

    def _on_camera_lost(self) -> None:
        self.guest_window.kiosk_view.set_camera_connected(False)
        self.admin_view.clear_live_preview("Mất kết nối camera")
        self.admin_view.update_camera_status("Mất kết nối camera! Vui lòng kết nối lại.")
        logger.warning("Camera connection lost during Live View.")

    def _focus_admin_window(self) -> None:
        self.admin_window.show()
        self.admin_window.raise_()
        self.admin_window.activateWindow()

    def _focus_guest_window(self) -> None:
        self.guest_window.show()
        self.guest_window.raise_()
        self.guest_window.activateWindow()

    def _move_guest_to_screen2(self) -> None:
        screens = QGuiApplication.screens()
        if len(screens) < 2:
            QMessageBox.information(
                self.admin_window,
                "Chỉ có 1 màn hình",
                "Hiện máy tính chỉ phát hiện 1 màn hình. Khi cắm thêm TV / màn hình phụ, "
                "bấm nút này để đẩy Cửa sổ Khách sang màn hình thứ 2.",
            )
            return
        geo = screens[1].availableGeometry()
        was_fs = self.guest_window.isFullScreen()
        if was_fs:
            self.guest_window.showNormal()
        self.guest_window.setGeometry(geo)
        self.guest_window.show()
        if was_fs or self.config.ui.fullscreen:
            self.guest_window.showFullScreen()

    def _on_guest_visibility_changed(self, visible: bool) -> None:
        if visible:
            self.admin_view.show_guest_btn.setText("📺 Tập trung cửa sổ Khách")
            self.admin_view.set_guest_status("Đang hiển thị cho khách")
        else:
            self.admin_view.show_guest_btn.setText("📺 Mở lại cửa sổ Khách")
            self.admin_view.set_guest_status("Cửa sổ Khách đang ẩn (bấm 'Mở lại' để hiện)")

    def _admin_reset_guest(self) -> None:
        if self.capture_engine.is_running:
            QMessageBox.warning(
                self.admin_window,
                "Đang chụp ảnh",
                "Khách đang trong lượt chụp. Vui lòng đợi chụp xong.",
            )
            return
        self._return_to_kiosk()

    def start_capture_session(self) -> None:
        if self.capture_engine.is_running or (
            self._pipeline_worker is not None and self._pipeline_worker.isRunning()
        ):
            return
        if self.camera is None or not self.camera.is_connected():
            QMessageBox.warning(
                self.guest_window,
                "Camera chưa sẵn sàng",
                "Không phát hiện camera đang kết nối. Ban tổ chức vui lòng kiểm tra ở cửa sổ Quản trị.",
            )
            return

        self.guest_window.show_capture(self.config.capture.photo_count)
        self.admin_view.set_guest_status(f"Đang chụp (0/{self.config.capture.photo_count})")

        tpl = self._get_active_template()
        worker = SessionPipelineWorker(
            camera=self.camera,
            config=self.config,
            template=tpl,
            session_manager=self.session_manager,
            share_provider=self.share_provider,
            capture_engine=self.capture_engine,
            compositor=self.compositor,
            parent=self,
        )
        worker.countdown_tick.connect(self._on_countdown_tick)
        worker.shutter_fired.connect(self._on_shutter_fired)
        worker.photo_captured.connect(self._on_photo_captured)
        worker.composing_started.connect(self._on_composing_started)
        worker.session_completed.connect(self._on_session_completed)
        worker.session_failed.connect(self._on_session_failed)

        self._pipeline_worker = worker
        worker.start()

    def _on_countdown_tick(self, shot_num: int, total: int, sec: int, is_initial: bool) -> None:
        self.guest_window.capture_view.on_countdown(shot_num, total, sec, is_initial)
        self.admin_view.set_guest_status(f"Đang đếm ngược ảnh {shot_num}/{total} ({sec}s)")
        if sec <= 3:
            self.sound.play("beep")

    def _on_shutter_fired(self, shot_num: int, total: int) -> None:
        self.guest_window.capture_view.on_shutter(shot_num, total)
        self.sound.play("shutter")

    def _on_photo_captured(self, shot_num: int, total: int, path: str) -> None:
        self.guest_window.capture_view.on_photo_saved(shot_num, path)
        self.admin_view.set_guest_status(f"Đã chụp {shot_num}/{total} ảnh")

    def _on_composing_started(self) -> None:
        self.guest_window.capture_view.on_composing()
        self.admin_view.set_guest_status("Đang ghép ảnh và tạo mã QR...")

    def _on_session_completed(self, metadata: SessionMetadata, session_dir_str: str) -> None:
        self.sound.play("complete")
        self.guest_window.show_result(metadata, Path(session_dir_str), self.config)
        self.admin_view.set_guest_status(f"Đang hiển thị QR ({metadata.session_id})")
        self.admin_view.refresh_history()

    def _on_session_failed(self, error_msg: str, preserved_paths: list) -> None:
        preserved_note = (
            f"\n\nĐã sao lưu an toàn {len(preserved_paths)} ảnh đã chụp trước khi lỗi."
            if preserved_paths
            else ""
        )
        QMessageBox.critical(
            self.guest_window,
            "Lỗi trong quá trình chụp",
            f"{error_msg}{preserved_note}",
        )
        self._return_to_kiosk()

    def _handle_retake(self) -> None:
        self._return_to_kiosk()
        self.start_capture_session()

    def _return_to_kiosk(self) -> None:
        connected = bool(self.camera and self.camera.is_connected())
        info_name = self.camera.get_camera_info().name if connected and self.camera else ""
        self.guest_window.kiosk_view.set_camera_connected(connected, info_name)
        self.guest_window.show_kiosk()
        self.admin_view.set_guest_status("Đang chờ ở màn hình START")

    def _on_config_updated(self, new_cfg: AppConfig) -> None:
        port_changed = new_cfg.sharing.port != self.config.sharing.port
        camera_changed = new_cfg.camera != self.config.camera
        self.config = new_cfg
        self.session_manager.config = new_cfg
        self.share_provider.sharing_cfg = new_cfg.sharing

        if port_changed:
            self.share_provider.stop()
            self.share_provider.start()

        self._apply_theme_and_config()
        self.guest_window.set_fullscreen(new_cfg.ui.fullscreen)

        if camera_changed:
            self._connect_camera()

    def _on_camera_reconnect(self, new_cfg: AppConfig) -> None:
        port_changed = new_cfg.sharing.port != self.config.sharing.port
        self.config = new_cfg
        self.session_manager.config = new_cfg
        self.share_provider.sharing_cfg = new_cfg.sharing
        if port_changed:
            self.share_provider.stop()
            self.share_provider.start()
        self._apply_theme_and_config()
        self._connect_camera()

    def shutdown(self) -> None:
        if self._shutting_down:
            return
        self._shutting_down = True
        self.guest_window.result_view.stop_timer()
        if self._pipeline_worker and self._pipeline_worker.isRunning():
            self._pipeline_worker.cancel()
            self._pipeline_worker.wait(2000)
        self.live_worker.stop()
        if self.camera is not None:
            self.camera.disconnect()
        self.share_provider.stop()
        # Allow GuestWindow to actually close on full shutdown
        self.guest_window.hide()
        self.guest_window.deleteLater()
        app = QApplication.instance()
        if app is not None:
            app.quit()
