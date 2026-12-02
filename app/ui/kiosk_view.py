"""Guest Kiosk Welcome screen: clean centered Live View + circular camera shutter button."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.core.config import AppConfig


class KioskView(QWidget):
    """Minimalist commercial Photobooth welcome screen with centered Live View & shutter button."""

    start_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 16, 24, 22)
        root.setSpacing(14)

        # Minimal top bar: Logo + Event Name on left, tiny status dot on right
        header = QHBoxLayout()
        header.setSpacing(12)

        self.logo_label = QLabel()
        self.logo_label.setFixedSize(52, 52)
        self.logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.addWidget(self.logo_label)

        self.event_title_label = QLabel("DIGITAL PHOTOBOOTH")
        self.event_title_label.setStyleSheet(
            "font-size: 22px; font-weight: 800; color: #FFFFFF; letter-spacing: 0.6px;"
        )
        header.addWidget(self.event_title_label, 1)

        self.camera_status_badge = QLabel("● Đang kết nối...")
        self.camera_status_badge.setStyleSheet(
            "background-color: rgba(15, 23, 42, 0.78); color: #FCD34D; "
            "padding: 7px 14px; border-radius: 14px; font-weight: 700; font-size: 12px;"
        )
        header.addWidget(self.camera_status_badge)
        root.addLayout(header)

        # Center: Full centered Live View frame
        preview_card = QFrame()
        preview_card.setObjectName("Card")
        preview_layout = QVBoxLayout(preview_card)
        preview_layout.setContentsMargins(14, 14, 14, 14)

        self.live_view_label = QLabel("Đang chờ tín hiệu camera...")
        self.live_view_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.live_view_label.setMinimumSize(640, 420)
        self.live_view_label.setStyleSheet(
            "background-color: #050B14; border-radius: 14px; color: #94A3B8; font-size: 16px;"
        )
        preview_layout.addWidget(self.live_view_label, 1)
        root.addWidget(preview_card, 1)

        # Bottom center: Circular camera shutter button (outer ring + inner round button)
        shutter_row = QHBoxLayout()
        shutter_row.addStretch(1)

        shutter_ring = QFrame()
        shutter_ring.setFixedSize(104, 104)
        shutter_ring.setStyleSheet(
            "background-color: rgba(11, 25, 44, 0.9); "
            "border: 4px solid #FFFFFF; "
            "border-radius: 52px;"
        )
        ring_layout = QVBoxLayout(shutter_ring)
        ring_layout.setContentsMargins(7, 7, 7, 7)
        ring_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.start_btn = QPushButton("")
        self.start_btn.setObjectName("ShutterButton")
        self.start_btn.setFixedSize(82, 82)
        self.start_btn.setToolTip("Bấm để chụp ảnh")
        self.start_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.start_btn.clicked.connect(self.start_requested.emit)
        ring_layout.addWidget(self.start_btn)

        shutter_row.addWidget(shutter_ring)
        shutter_row.addStretch(1)
        root.addLayout(shutter_row)

    def apply_config(self, config: AppConfig, template_name: str) -> None:
        self.event_title_label.setText(config.event_name or "DIGITAL PHOTOBOOTH")
        logo_file = config.resolve_path(config.logo_path)
        if logo_file.is_file():
            pm = QPixmap(str(logo_file))
            if not pm.isNull():
                self.logo_label.setPixmap(
                    pm.scaled(
                        48,
                        48,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
                return
        self.logo_label.clear()

    def set_camera_connected(self, connected: bool, cam_name: str = "") -> None:
        self.start_btn.setEnabled(connected)
        if connected:
            self.camera_status_badge.setText("● Sẵn sàng")
            self.camera_status_badge.setStyleSheet(
                "background-color: rgba(20, 83, 45, 0.78); color: #86EFAC; "
                "padding: 7px 14px; border-radius: 14px; font-weight: 700; font-size: 12px;"
            )
        else:
            self.camera_status_badge.setText("● Chưa có camera")
            self.camera_status_badge.setStyleSheet(
                "background-color: rgba(127, 29, 29, 0.85); color: #FCA5A5; "
                "padding: 7px 14px; border-radius: 14px; font-weight: 700; font-size: 12px;"
            )
            self.live_view_label.setPixmap(QPixmap())
            self.live_view_label.setText("Đang chờ kết nối camera...")

    def update_frame(self, qimg: QImage) -> None:
        if qimg.isNull():
            return
        pm = QPixmap.fromImage(qimg).scaled(
            self.live_view_label.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.live_view_label.setPixmap(pm)
