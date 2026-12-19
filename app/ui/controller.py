"""Unified controller coordinating GuestWindow, AdminWindow, Canon DSLR, Frame Picker, and Public QR."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QMessageBox

from app.camera.base import CameraProvider
from app.camera.canon_provider import CanonDSLRProvider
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
from app.ui.workers import CaptureSessionWorker, FinalizeSessionWorker, LiveViewWorker

logger = get_logger("ui.controller")


class PhotoboothController(QObject):
    """Runs ONE unified Canon Photobooth app with two separate windows (Guest + Admin)."""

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
        self._capture_worker: CaptureSessionWorker | None = None
        self._finalize_worker: FinalizeSessionWorker | None = None
        self._pending_session: tuple[SessionMetadata, Path, list[Path]] | None = None
        self._selected_photos: list[Path] | None = None
        self._last_session_dir: Path | None = None
        self._shutting_down = False

        self.guest_window = GuestWindow(compositor=self.compositor)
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

        # Periodically refresh Public Tunnel status in Admin until ready
        self._status_poll = QTimer(self)
        self._status_poll.setInterval(2500)
        self._status_poll.timeout.connect(self.admin_view.refresh_server_status)
        self._status_poll.start()

        self._wire_signals()
        self._apply_theme_and_config()
        self._connect_camera()
        self.live_worker.start()

    def show_windows(self) -> None:
        screens = QGuiApplication.screens()
        self.admin_window.show()
        if len(screens) >= 2:
            self._move_guest_to_screen2()
        else:
            self.guest_window.show()
        if self.config.ui.fullscreen:
            self.guest_window.set_fullscreen(True)

    def _wire_signals(self) -> None:
        self.guest_window.start_requested.connect(self.start_capture_session)
        self.guest_window.photos_confirmed.connect(self._on_photos_confirmed)
        self.guest_window.back_to_photos_requested.connect(self._on_back_to_photos)
        self.guest_window.frame_confirmed.connect(self._on_frame_confirmed)
        self.guest_window.done_requested.connect(self._return_to_kiosk)
        self.guest_window.retake_requested.connect(self._handle_retake)
        self.guest_window.admin_focus_requested.connect(self._focus_admin_window)
        self.guest_window.visibility_changed.connect(self._on_guest_visibility_changed)

        self.admin_view.config_saved.connect(self._on_config_updated)
        self.admin_view.camera_reconnect_requested.connect(self._on_camera_reconnect)
        self.admin_view.launch_digicam_requested.connect(self._launch_digicamcontrol)
        self.admin_view.restart_tunnel_requested.connect(self._restart_tunnel)
        self.admin_view.reload_templates_requested.connect(self._reload_templates)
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

    def _reload_templates(self) -> None:
        self.templates = discover_templates(self.config.resolve_path(self.config.templates_dir))
        self.admin_view.load_from_config(self.config, self.templates)
        self._apply_theme_and_config()
        QMessageBox.information(
            self.admin_window,
            "Đã tải lại khung ảnh",
            f"Đã tìm thấy {len(self.templates)} khung ảnh trong thư mục templates.",
        )

    def _launch_digicamcontrol(self) -> None:
        cam = self.camera if isinstance(self.camera, CanonDSLRProvider) else CanonDSLRProvider(
            digicam_url=self.config.camera.digicam_url,
            digicam_exe_dir=self.config.camera.digicam_exe_dir,
        )
        ok, msg = cam.launch_digicamcontrol_gui()
        if ok:
            QMessageBox.information(self.admin_window, "digiCamControl", msg)
        else:
            QMessageBox.warning(self.admin_window, "Chưa có digiCamControl", msg)

    def _restart_tunnel(self) -> None:
        self.share_provider.restart_tunnel()
        self.admin_view.refresh_server_status()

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
            lv_note = "" if info.details.get("live_view", True) else " (Chế độ CLI: không có Live View)"
            self.admin_view.update_camera_status(
                f"Đã kết nối: {info.name} ({info.resolution[0]}×{info.resolution[1]}){lv_note}"
            )
        else:
            self.live_worker.set_camera(None)
            self.guest_window.kiosk_view.set_camera_connected(False)
            self.admin_view.clear_live_preview("Chưa kết nối máy ảnh Canon")
            err = (
                self.camera.last_error
                if isinstance(self.camera, CanonDSLRProvider) and self.camera.last_error
                else "Chưa kết nối được máy ảnh Canon. Kiểm tra cáp USB, bật máy ảnh và digiCamControl Webserver."
            )
            self.admin_view.update_camera_status(err)

    def _on_live_frame(self, qimg) -> None:
        if self.guest_window.isVisible():
            self.guest_window.update_live_frame(qimg)
        if self.admin_window.isVisible():
            self.admin_view.update_frame(qimg)

    def _on_camera_lost(self) -> None:
        self.guest_window.kiosk_view.set_camera_connected(False)
        self.admin_view.clear_live_preview("Mất kết nối máy ảnh Canon")
        self.admin_view.update_camera_status("Mất kết nối máy ảnh Canon! Vui lòng kiểm tra USB / pin.")
        logger.warning("Canon camera connection lost during Live View.")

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
                "Hiện máy tính chỉ phát hiện 1 màn hình. Khi cắm thêm màn hình phụ/TV, "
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
        if self.capture_engine.is_running or (
            self._finalize_worker is not None and self._finalize_worker.isRunning()
        ):
            QMessageBox.warning(
                self.admin_window,
                "Đang xử lý",
                "Khách đang trong lượt chụp hoặc đang tạo QR. Vui lòng đợi vài giây.",
            )
            return
        self._pending_session = None
        self._selected_photos = None
        self._return_to_kiosk()

    def start_capture_session(self) -> None:
        if self.capture_engine.is_running or (
            self._capture_worker is not None and self._capture_worker.isRunning()
        ):
            return
        if self.camera is None or not self.camera.is_connected():
            QMessageBox.warning(
                self.guest_window,
                "Máy ảnh Canon chưa sẵn sàng",
                "Chưa phát hiện máy ảnh Canon đang kết nối. Ban tổ chức vui lòng kiểm tra ở cửa sổ Quản trị.",
            )
            return

        self._pending_session = None
        self._selected_photos = None
        self.guest_window.show_capture(self.config.capture.photo_count)
        self.admin_view.set_guest_status(f"Đang chụp (0/{self.config.capture.photo_count})")

        tpl = self._get_active_template()
        worker = CaptureSessionWorker(
            camera=self.camera,
            config=self.config,
            default_template=tpl,
            capture_engine=self.capture_engine,
            parent=self,
        )
        worker.countdown_tick.connect(self._on_countdown_tick)
        worker.shutter_fired.connect(self._on_shutter_fired)
        worker.photo_captured.connect(self._on_photo_captured)
        worker.capture_completed.connect(self._on_capture_completed)
        worker.capture_failed.connect(self._on_session_failed)

        self._capture_worker = worker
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

    def _required_frame_slots(self) -> int:
        if not self.templates:
            return 4
        slot_counts = [len(t.slots) for t in self.templates.values() if t.slots]
        return min(slot_counts) if slot_counts else 4

    def _on_capture_completed(
        self, metadata: SessionMetadata, session_dir_str: str, photo_path_strs: list
    ) -> None:
        session_dir = Path(session_dir_str)
        photo_paths = [Path(p) for p in photo_path_strs]
        self._pending_session = (metadata, session_dir, photo_paths)
        self._selected_photos = None
        self.templates = discover_templates(self.config.resolve_path(self.config.templates_dir))

        target_slots = self._required_frame_slots()
        if len(photo_paths) > target_slots:
            self.admin_view.set_guest_status(
                f"Khách đang chọn {target_slots}/{len(photo_paths)} ảnh ưng ý ({metadata.session_id})"
            )
            self.guest_window.show_photo_select(photo_paths, target_slots, self.config)
            return

        if self.config.capture.select_frame_after_capture and len(self.templates) >= 1:
            self.admin_view.set_guest_status(f"Khách đang chọn khung ({metadata.session_id})")
            self.guest_window.show_frame_select(
                photo_paths, self.templates, self.config, can_reselect_photos=False
            )
        else:
            default_tpl = self._get_active_template()
            self.guest_window.capture_view.on_composing()
            self._start_finalize(default_tpl.template_id)

    def _on_photos_confirmed(self, chosen_paths: list) -> None:
        if self._pending_session is None:
            return
        metadata, _session_dir, all_paths = self._pending_session
        self._selected_photos = [Path(p) for p in chosen_paths]
        if self.config.capture.select_frame_after_capture and len(self.templates) >= 1:
            self.admin_view.set_guest_status(f"Khách đang chọn khung ({metadata.session_id})")
            self.guest_window.show_frame_select(
                self._selected_photos,
                self.templates,
                self.config,
                can_reselect_photos=len(all_paths) > self._required_frame_slots(),
            )
        else:
            default_tpl = self._get_active_template()
            self._start_finalize(default_tpl.template_id)

    def _on_back_to_photos(self) -> None:
        if self._pending_session is None:
            return
        metadata, _session_dir, all_paths = self._pending_session
        target_slots = self._required_frame_slots()
        self.admin_view.set_guest_status(
            f"Khách chọn lại {target_slots}/{len(all_paths)} ảnh ({metadata.session_id})"
        )
        self.guest_window.show_photo_select(
            all_paths,
            target_slots,
            self.config,
            preselected=self._selected_photos,
        )

    def _on_frame_confirmed(self, template_id: str) -> None:
        self._start_finalize(template_id)

    def _start_finalize(self, template_id: str) -> None:
        if self._pending_session is None:
            return
        if self._finalize_worker is not None and self._finalize_worker.isRunning():
            return

        metadata, session_dir, photo_paths = self._pending_session
        chosen = self._selected_photos or photo_paths
        tpl = self.templates.get(template_id) or self._get_active_template()
        self.admin_view.set_guest_status(f"Đang ghép khung '{tpl.name}' và tạo mã QR Public...")

        worker = FinalizeSessionWorker(
            metadata=metadata,
            session_dir=session_dir,
            photo_paths=chosen,
            template=tpl,
            config=self.config,
            session_manager=self.session_manager,
            share_provider=self.share_provider,
            compositor=self.compositor,
            parent=self,
        )
        worker.session_completed.connect(self._on_session_completed)
        worker.session_failed.connect(self._on_session_failed)
        self._finalize_worker = worker
        worker.start()

    def _on_session_completed(self, metadata: SessionMetadata, session_dir_str: str) -> None:
        self._pending_session = None
        self._selected_photos = None
        self._last_session_dir = Path(session_dir_str)
        self.sound.play("complete")
        is_pub = metadata.share_url.startswith("https://")
        self.guest_window.show_result(metadata, Path(session_dir_str), self.config, is_public_url=is_pub)
        self.admin_view.set_guest_status(f"Đang hiển thị QR ({metadata.session_id})")
        self.admin_view.refresh_history()

    def _on_session_failed(self, error_msg: str, preserved_paths: list) -> None:
        self._pending_session = None
        self._selected_photos = None
        preserved_note = (
            f"\n\nĐã sao lưu an toàn {len(preserved_paths)} ảnh gốc đã chụp."
            if preserved_paths
            else ""
        )
        QMessageBox.critical(
            self.guest_window,
            "Lỗi trong quá trình xử lý",
            f"{error_msg}{preserved_note}",
        )
        self._return_to_kiosk()

    def _handle_retake(self) -> None:
        # Khóa link QR của lượt cũ (ảnh vẫn giữ trên máy để Admin xem ở Lịch sử),
        # để người khác không mở lại được ảnh khách vừa bỏ.
        old_dir = self._pending_session[1] if self._pending_session else self._last_session_dir
        if old_dir is not None:
            try:
                self.session_manager.mark_retaken(old_dir)
            except Exception as exc:
                logger.warning("Could not mark session as retaken: %s", exc)
        self._last_session_dir = None
        self._pending_session = None
        self._selected_photos = None
        self._return_to_kiosk()
        self.start_capture_session()

    def _return_to_kiosk(self) -> None:
        connected = bool(self.camera and self.camera.is_connected())
        info_name = self.camera.get_camera_info().name if connected and self.camera else ""
        self.guest_window.kiosk_view.set_camera_connected(connected, info_name)
        self.guest_window.show_kiosk()
        self.admin_view.set_guest_status("Đang chờ ở màn hình START")

    def _on_config_updated(self, new_cfg: AppConfig) -> None:
        share_changed = (
            new_cfg.sharing.port != self.config.sharing.port
            or new_cfg.sharing.mode != self.config.sharing.mode
        )
        camera_changed = new_cfg.camera != self.config.camera
        self.config = new_cfg
        self.session_manager.config = new_cfg
        self.share_provider.sharing_cfg = new_cfg.sharing

        if share_changed:
            self.share_provider.stop()
            self.share_provider.start()
            self.admin_view.refresh_server_status()

        self._apply_theme_and_config()
        self.guest_window.set_fullscreen(new_cfg.ui.fullscreen)

        if camera_changed:
            self._connect_camera()

    def _on_camera_reconnect(self, new_cfg: AppConfig) -> None:
        self.config = new_cfg
        self.session_manager.config = new_cfg
        self.share_provider.sharing_cfg = new_cfg.sharing
        self._apply_theme_and_config()
        self._connect_camera()

    def shutdown(self) -> None:
        if self._shutting_down:
            return
        self._shutting_down = True
        self._status_poll.stop()
        self.guest_window.result_view.stop_timer()
        if self._capture_worker and self._capture_worker.isRunning():
            self._capture_worker.cancel()
            self._capture_worker.wait(2000)
        if self._finalize_worker and self._finalize_worker.isRunning():
            self._finalize_worker.wait(3000)
        self.live_worker.stop()
        if self.camera is not None:
            self.camera.disconnect()
        self.share_provider.stop()
        self.guest_window.hide()
        self.guest_window.deleteLater()
        app = QApplication.instance()
        if app is not None:
            app.quit()
