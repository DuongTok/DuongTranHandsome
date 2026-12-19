"""Prom Night QR Result view: final framed photo beside decorated QR card over stage backdrop."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.core.config import AppConfig
from app.core.models import SessionMetadata


class ResultView(QWidget):
    """Displays the final framed photo alongside the decorated Prom Night QR card."""

    done_requested = Signal()
    retake_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setStyleSheet("background: transparent;")
        self._seconds_left = 45
        self._last_share_url = ""
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._on_tick)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(150, 86, 150, 34)
        root.setSpacing(18)

        # Center row: Left = Final framed photostrip | Right = Decorated Prom Night QR card
        root.addStretch(1)
        center_row = QHBoxLayout()
        center_row.setSpacing(36)
        center_row.addStretch(1)

        photo_frame = QFrame()
        photo_frame.setStyleSheet(
            "background-color: rgba(247, 232, 197, 0.96); "
            "border: 4px solid #E5B34B; border-radius: 22px;"
        )
        pf_layout = QVBoxLayout(photo_frame)
        pf_layout.setContentsMargins(10, 10, 10, 10)
        self.photo_preview_label = QLabel()
        self.photo_preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.photo_preview_label.setStyleSheet("border: none; background: transparent; border-radius: 14px;")
        pf_layout.addWidget(self.photo_preview_label)
        center_row.addWidget(photo_frame, 0, Qt.AlignmentFlag.AlignCenter)

        qr_wrap = QLabel()
        self.qr_image_label = qr_wrap
        self.qr_image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.qr_image_label.setStyleSheet(
            "background-color: #F7EDD6; border: 4px solid #E5B34B; "
            "border-radius: 28px; padding: 8px;"
        )
        center_row.addWidget(self.qr_image_label, 0, Qt.AlignmentFlag.AlignCenter)

        center_row.addStretch(1)
        root.addLayout(center_row)
        root.addStretch(1)

        # Hidden reference label for automated tests
        self.url_label = QLabel("")
        self.url_label.setVisible(False)

        # Clean compact golden pill row: Retake + Done + subtle countdown pill (keeps disco balls 100% clear!)
        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        btn_row.setSpacing(14)

        self.retake_btn = QPushButton("↺")
        self.retake_btn.setToolTip("Chụp lại")
        self.retake_btn.setFixedSize(56, 52)
        self.retake_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.retake_btn.setStyleSheet(
            "background-color: #F7E8C5; color: #6E0B17; font-size: 22px; font-weight: 900; "
            "border-radius: 26px; border: 3px solid #E5B34B;"
        )
        self.retake_btn.clicked.connect(self._handle_retake)
        btn_row.addWidget(self.retake_btn)

        self.done_btn = QPushButton("✓  XONG")
        self.done_btn.setMinimumSize(170, 52)
        self.done_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.done_btn.setStyleSheet(
            "background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #FFF0B8, stop:1 #DDA032); "
            "color: #540710; font-size: 17px; font-weight: 900; border-radius: 26px; "
            "padding: 8px 26px; border: 3px solid #FFF9E2;"
        )
        self.done_btn.clicked.connect(self._handle_done)
        btn_row.addWidget(self.done_btn)

        self.auto_return_label = QLabel("45s")
        self.auto_return_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.auto_return_label.setFixedSize(64, 52)
        self.auto_return_label.setStyleSheet(
            "background-color: rgba(247, 232, 197, 0.92); color: #6B0A16; "
            "border: 3px solid #E5B34B; border-radius: 26px; font-weight: 900; font-size: 14px;"
        )
        btn_row.addWidget(self.auto_return_label)

        btn_row.addStretch(1)
        root.addLayout(btn_row)

    def show_session_result(
        self,
        metadata: SessionMetadata,
        session_dir: Path,
        config: AppConfig,
        is_public_url: bool = True,
    ) -> None:
        self._last_share_url = metadata.share_url
        self.url_label.setText(metadata.share_url)

        final_file = (session_dir / metadata.final_photo) if metadata.final_photo else None
        is_landscape = False
        if final_file is not None and final_file.is_file():
            fpm = QPixmap(str(final_file))
            is_landscape = fpm.width() > fpm.height()
            max_w, max_h = (470, 350) if is_landscape else (210, 500)
            self.photo_preview_label.setPixmap(
                fpm.scaled(
                    max_w,
                    max_h,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        else:
            self.photo_preview_label.clear()

        qr_file = session_dir / metadata.qr_code_path
        if qr_file.is_file():
            qpm = QPixmap(str(qr_file))
            qr_w, qr_h = (365, 435) if is_landscape else (390, 465)
            self.qr_image_label.setPixmap(
                qpm.scaled(
                    qr_w,
                    qr_h,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        else:
            self.qr_image_label.setText("...")

        self.retake_btn.setVisible(config.capture.allow_retake)
        self._seconds_left = config.capture.auto_return_sec
        self.auto_return_label.setText(f"{self._seconds_left}s")
        self._timer.start()

    def stop_timer(self) -> None:
        self._timer.stop()

    def _on_tick(self) -> None:
        self._seconds_left -= 1
        if self._seconds_left <= 0:
            self._handle_done()
            return
        self.auto_return_label.setText(f"{self._seconds_left}s")

    def _handle_done(self) -> None:
        self._timer.stop()
        self.done_requested.emit()

    def _handle_retake(self) -> None:
        self._timer.stop()
        self.retake_requested.emit()
