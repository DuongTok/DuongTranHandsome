"""Background QThread workers for non-blocking Live View and capture/compositing."""

from __future__ import annotations

import threading
from pathlib import Path

from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from app.camera.base import CameraProvider
from app.core.capture_engine import CaptureCallbacks, CaptureEngine
from app.core.config import AppConfig
from app.core.logger import get_logger
from app.core.models import SessionMetadata, SessionStatus, TemplateConfig
from app.core.session_manager import SessionManager
from app.imaging.compositor import PhotoCompositor
from app.sharing.base import ShareProvider
from app.sharing.qr_generator import generate_qr_code
from app.ui.theme import rgb_array_to_qimage

logger = get_logger("ui.workers")


class LiveViewWorker(QThread):
    """Continuously polls frames from the active CameraProvider at ~30 FPS."""

    frame_ready = Signal(QImage)
    connection_lost = Signal()

    def __init__(self, camera: CameraProvider | None = None, parent=None) -> None:
        super().__init__(parent)
        self._camera = camera
        self._running = False
        self._paused = False
        self._lock = threading.Lock()
        self._was_connected = False

    def set_camera(self, camera: CameraProvider | None) -> None:
        with self._lock:
            self._camera = camera
            self._was_connected = bool(camera and camera.is_connected())

    def set_paused(self, paused: bool) -> None:
        with self._lock:
            self._paused = paused

    def stop(self) -> None:
        self._running = False
        self.wait(2000)

    def run(self) -> None:
        self._running = True
        while self._running:
            with self._lock:
                cam = self._camera
                paused = self._paused

            if cam is None or paused:
                self.msleep(50)
                continue

            if not cam.is_connected():
                if self._was_connected:
                    self._was_connected = False
                    self.connection_lost.emit()
                self.msleep(120)
                continue

            self._was_connected = True
            try:
                frame = cam.get_frame()
                if frame is not None:
                    self.frame_ready.emit(rgb_array_to_qimage(frame))
                elif not cam.is_connected():
                    self._was_connected = False
                    self.connection_lost.emit()
            except Exception as exc:
                logger.debug("LiveViewWorker frame error: %s", exc)
            self.msleep(33)


class SessionPipelineWorker(QThread):
    """Runs automated capture, photo compositing, and QR code generation off the UI thread."""

    countdown_tick = Signal(int, int, int, bool)  # (shot_num, total, sec_left, is_initial)
    shutter_fired = Signal(int, int)
    photo_captured = Signal(int, int, str)
    composing_started = Signal()
    session_completed = Signal(object, str)  # (SessionMetadata, session_dir_str)
    session_failed = Signal(str, list)  # (error_msg, preserved_photo_paths)

    def __init__(
        self,
        camera: CameraProvider,
        config: AppConfig,
        template: TemplateConfig,
        session_manager: SessionManager,
        share_provider: ShareProvider,
        capture_engine: CaptureEngine,
        compositor: PhotoCompositor,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.camera = camera
        self.config = config
        self.template = template
        self.session_manager = session_manager
        self.share_provider = share_provider
        self.capture_engine = capture_engine
        self.compositor = compositor
        self.cancel_event = threading.Event()

    def cancel(self) -> None:
        self.cancel_event.set()

    def run(self) -> None:
        callbacks = CaptureCallbacks(
            on_countdown=lambda shot, total, sec: self.countdown_tick.emit(shot, total, sec, True),
            on_waiting_next=lambda shot, total, sec: self.countdown_tick.emit(shot, total, sec, False),
            on_shutter=lambda shot, total: self.shutter_fired.emit(shot, total),
            on_photo_saved=lambda shot, total, path: self.photo_captured.emit(shot, total, str(path)),
        )

        try:
            result = self.capture_engine.run_session(
                camera=self.camera,
                template_id=self.template.template_id,
                template_name=self.template.name,
                photo_count=self.config.capture.photo_count,
                initial_countdown_sec=self.config.capture.initial_countdown_sec,
                interval_sec=self.config.capture.interval_sec,
                callbacks=callbacks,
                cancel_event=self.cancel_event,
            )
        except Exception as exc:
            self.session_failed.emit(str(exc), [])
            return

        if not result.success:
            self.session_failed.emit(
                result.error_message,
                [str(p) for p in result.photo_paths],
            )
            return

        self.composing_started.emit()
        metadata = result.metadata
        session_dir = result.session_dir

        try:
            final_path = session_dir / "final_photo.jpg"
            logo_path = self.config.resolve_path(self.config.logo_path)
            self.compositor.compose(
                photo_paths=result.photo_paths,
                template=self.template,
                output_path=final_path,
                event_name=self.config.event_name,
                event_date=self.config.event_date,
                logo_path=logo_path if logo_path.is_file() else None,
            )

            share_url = self.share_provider.build_session_url(metadata, session_dir)
            qr_path = session_dir / "qrcode.png"
            generate_qr_code(share_url, qr_path)

            metadata.final_photo = final_path.name
            metadata.qr_code_path = qr_path.name
            metadata.share_url = share_url
            metadata.status = SessionStatus.COMPLETED.value
            self.session_manager.save_metadata(session_dir, metadata)

            self.session_completed.emit(metadata, str(session_dir))
        except Exception as exc:
            err = f"Lỗi xử lý ảnh hoặc tạo QR: {exc}"
            logger.exception("Post-capture pipeline failed")
            metadata.status = SessionStatus.PARTIAL_ERROR.value
            metadata.error_message = err
            self.session_manager.save_metadata(session_dir, metadata)
            self.session_failed.emit(err, [str(p) for p in result.photo_paths])
