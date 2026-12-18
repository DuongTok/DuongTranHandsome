"""Background QThread workers for non-blocking Live View, Capture, and Post-Frame Finalization."""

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
    """Continuously polls Live View frames from the active Canon/Mock CameraProvider."""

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
                self.msleep(60)
                continue

            if not cam.is_connected():
                if self._was_connected:
                    self._was_connected = False
                    self.connection_lost.emit()
                self.msleep(150)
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
            self.msleep(50)


class CaptureSessionWorker(QThread):
    """Phase 1 worker: runs countdown and captures all original photos."""

    countdown_tick = Signal(int, int, int, bool)  # (shot_num, total, sec_left, is_initial)
    shutter_fired = Signal(int, int)
    photo_captured = Signal(int, int, str)
    capture_completed = Signal(object, str, list)  # (SessionMetadata, session_dir_str, list[str])
    capture_failed = Signal(str, list)

    def __init__(
        self,
        camera: CameraProvider,
        config: AppConfig,
        default_template: TemplateConfig,
        capture_engine: CaptureEngine,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.camera = camera
        self.config = config
        self.default_template = default_template
        self.capture_engine = capture_engine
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
                template_id=self.default_template.template_id,
                template_name=self.default_template.name,
                photo_count=self.config.capture.photo_count,
                initial_countdown_sec=self.config.capture.initial_countdown_sec,
                interval_sec=self.config.capture.interval_sec,
                callbacks=callbacks,
                cancel_event=self.cancel_event,
            )
        except Exception as exc:
            self.capture_failed.emit(str(exc), [])
            return

        if not result.success:
            self.capture_failed.emit(result.error_message, [str(p) for p in result.photo_paths])
            return

        self.capture_completed.emit(
            result.metadata,
            str(result.session_dir),
            [str(p) for p in result.photo_paths],
        )


class FinalizeSessionWorker(QThread):
    """Phase 2 worker: composes high-res photo with the guest's chosen frame & builds Public QR."""

    session_completed = Signal(object, str)  # (SessionMetadata, session_dir_str)
    session_failed = Signal(str, list)

    def __init__(
        self,
        metadata: SessionMetadata,
        session_dir: Path,
        photo_paths: list[Path],
        template: TemplateConfig,
        config: AppConfig,
        session_manager: SessionManager,
        share_provider: ShareProvider,
        compositor: PhotoCompositor,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.metadata = metadata
        self.session_dir = session_dir
        self.photo_paths = photo_paths
        self.template = template
        self.config = config
        self.session_manager = session_manager
        self.share_provider = share_provider
        self.compositor = compositor

    def run(self) -> None:
        try:
            final_path = self.session_dir / "final_photo.jpg"
            logo_path = self.config.resolve_path(self.config.logo_path)
            self.compositor.compose(
                photo_paths=self.photo_paths,
                template=self.template,
                output_path=final_path,
                event_name=self.config.event_name,
                event_date=self.config.effective_event_date(),
                logo_path=logo_path if logo_path.is_file() else None,
            )

            share_url = self.share_provider.build_session_url(self.metadata, self.session_dir)
            qr_path = self.session_dir / "qrcode.png"
            generate_qr_code(share_url, qr_path)

            self.metadata.template_id = self.template.template_id
            self.metadata.template_name = self.template.name
            self.metadata.final_photo = final_path.name
            self.metadata.qr_code_path = qr_path.name
            self.metadata.share_url = share_url
            self.metadata.status = SessionStatus.COMPLETED.value
            self.session_manager.save_metadata(self.session_dir, self.metadata)

            self.session_completed.emit(self.metadata, str(self.session_dir))
        except Exception as exc:
            err = f"Lỗi ghép khung ảnh hoặc tạo mã QR: {exc}"
            logger.exception("FinalizeSessionWorker failed")
            self.metadata.status = SessionStatus.PARTIAL_ERROR.value
            self.metadata.error_message = err
            self.session_manager.save_metadata(self.session_dir, self.metadata)
            self.session_failed.emit(err, [str(p) for p in self.photo_paths])
