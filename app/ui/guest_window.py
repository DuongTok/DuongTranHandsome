"""Dedicated Guest-facing window with bright Prom Night velvet-curtain & disco backdrop."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtGui import QImage, QKeySequence, QShortcut
from PySide6.QtWidgets import QMainWindow

from app.core.config import AppConfig
from app.core.models import SessionMetadata, TemplateConfig
from app.imaging.compositor import PhotoCompositor
from app.ui.capture_view import CaptureView
from app.ui.frame_select_view import FrameSelectView
from app.ui.kiosk_view import KioskView
from app.ui.photo_select_view import PhotoSelectView
from app.ui.prom_widgets import PromBackdropStack
from app.ui.result_view import ResultView


class GuestWindow(QMainWindow):
    """Glamorous Prom Night Photobooth window shown directly to guests."""

    PAGE_KIOSK = 0
    PAGE_CAPTURE = 1
    PAGE_PHOTO_SELECT = 2
    PAGE_FRAME_SELECT = 3
    PAGE_RESULT = 4

    start_requested = Signal()
    photos_confirmed = Signal(list)
    frame_confirmed = Signal(str)
    back_to_photos_requested = Signal()
    retake_requested = Signal()
    done_requested = Signal()
    admin_focus_requested = Signal()
    visibility_changed = Signal(bool)

    def __init__(self, compositor: PhotoCompositor, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("The Last Dance • Prom Night NITC 2026")
        self.resize(1366, 768)
        self.setMinimumSize(960, 600)

        self.stack = PromBackdropStack()
        self.setCentralWidget(self.stack)

        self.kiosk_view = KioskView()
        self.capture_view = CaptureView()
        self.photo_select_view = PhotoSelectView()
        self.frame_select_view = FrameSelectView(compositor=compositor)
        self.result_view = ResultView()

        self.stack.addWidget(self.kiosk_view)
        self.stack.addWidget(self.capture_view)
        self.stack.addWidget(self.photo_select_view)
        self.stack.addWidget(self.frame_select_view)
        self.stack.addWidget(self.result_view)

        self.kiosk_view.start_requested.connect(self.start_requested.emit)
        self.photo_select_view.photos_confirmed.connect(self.photos_confirmed.emit)
        self.photo_select_view.retake_requested.connect(self.retake_requested.emit)
        self.frame_select_view.frame_confirmed.connect(self.frame_confirmed.emit)
        self.frame_select_view.back_to_photos_requested.connect(self.back_to_photos_requested.emit)
        self.frame_select_view.retake_requested.connect(self.retake_requested.emit)
        self.result_view.done_requested.connect(self.done_requested.emit)
        self.result_view.retake_requested.connect(self.retake_requested.emit)

        fs_sc = QShortcut(QKeySequence("F11"), self)
        fs_sc.activated.connect(self.toggle_fullscreen)
        admin_sc = QShortcut(QKeySequence("Ctrl+Shift+A"), self)
        admin_sc.activated.connect(self.admin_focus_requested.emit)

    def toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def set_fullscreen(self, enabled: bool) -> None:
        if enabled and not self.isFullScreen():
            self.showFullScreen()
        elif not enabled and self.isFullScreen():
            self.showNormal()

    def show_kiosk(self) -> None:
        self.result_view.stop_timer()
        self.stack.setCurrentIndex(self.PAGE_KIOSK)

    def show_capture(self, total_photos: int) -> None:
        self.kiosk_view.start_btn.setEnabled(False)
        self.capture_view.reset_for_session(total_photos)
        self.stack.setCurrentIndex(self.PAGE_CAPTURE)

    def show_photo_select(
        self,
        photo_paths: list[Path],
        target_count: int,
        config: AppConfig,
        preselected: list[Path] | None = None,
    ) -> None:
        self.photo_select_view.load_photos(
            photo_paths=photo_paths,
            target_count=target_count,
            allow_retake=config.capture.allow_retake,
            preselected=preselected,
        )
        self.stack.setCurrentIndex(self.PAGE_PHOTO_SELECT)

    def show_frame_select(
        self,
        photo_paths: list[Path],
        templates: dict[str, TemplateConfig],
        config: AppConfig,
        can_reselect_photos: bool = False,
    ) -> None:
        self.frame_select_view.retake_btn.setEnabled(True)
        self.frame_select_view.load_session_photos(
            photo_paths,
            templates,
            config,
            can_reselect_photos=can_reselect_photos,
        )
        self.stack.setCurrentIndex(self.PAGE_FRAME_SELECT)

    def show_result(
        self,
        metadata: SessionMetadata,
        session_dir: Path,
        config: AppConfig,
        is_public_url: bool = True,
    ) -> None:
        self.result_view.show_session_result(metadata, session_dir, config, is_public_url=is_public_url)
        self.stack.setCurrentIndex(self.PAGE_RESULT)

    def update_live_frame(self, qimg: QImage) -> None:
        idx = self.stack.currentIndex()
        if idx == self.PAGE_KIOSK:
            self.kiosk_view.update_frame(qimg)
        elif idx == self.PAGE_CAPTURE:
            self.capture_view.update_frame(qimg)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.visibility_changed.emit(True)

    def closeEvent(self, event) -> None:
        self.result_view.stop_timer()
        self.hide()
        self.visibility_changed.emit(False)
        event.ignore()
