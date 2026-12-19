"""Guest Kiosk Welcome screen: zero text clutter, centered framed Live View + round gold shutter."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from app.core.config import AppConfig
from app.ui.prom_widgets import CircularShutterButton, FramedLiveView


class KioskView(QWidget):
    """Pure visual Prom Night welcome screen sitting over the red-velvet disco stage backdrop."""

    start_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setStyleSheet("background: transparent;")
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        # Generous margins keep the red velvet swags, disco balls, and cream star border visible!
        root.setContentsMargins(140, 82, 140, 32)
        root.setSpacing(14)

        self.live_view = FramedLiveView()
        root.addWidget(self.live_view, 1)

        shutter_row = QHBoxLayout()
        shutter_row.addStretch(1)
        self.start_btn = CircularShutterButton()
        self.start_btn.setToolTip("Bấm để chụp ảnh")
        self.start_btn.clicked.connect(self.start_requested.emit)
        shutter_row.addWidget(self.start_btn)
        shutter_row.addStretch(1)
        root.addLayout(shutter_row)

    def apply_config(self, config: AppConfig, template_name: str) -> None:
        # Intentionally minimal: no text labels on the guest welcome stage
        return

    def set_camera_connected(self, connected: bool, cam_name: str = "") -> None:
        self.start_btn.setEnabled(connected)
        self.live_view.set_disconnected(not connected)

    def update_frame(self, qimg: QImage) -> None:
        if qimg.isNull():
            return
        self.live_view.set_pixmap(QPixmap.fromImage(qimg))
