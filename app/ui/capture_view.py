"""Bright Prom Night automated multi-shot capture view (minimal text, warm gold & cream)."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from app.ui.prom_widgets import FramedLiveView


class CaptureView(QWidget):
    """Displays cream-gold framed Live View, compact shot counter, huge golden countdown, and Polaroid thumbs."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setStyleSheet("background: transparent;")
        self._total_photos = 3
        self._thumbs: list[QLabel] = []
        self._flash_timer = QTimer(self)
        self._flash_timer.setSingleShot(True)
        self._flash_timer.timeout.connect(self._clear_flash)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(118, 78, 118, 36)
        root.setSpacing(12)

        # Clean floating top pills: shot counter + big countdown
        top_bar = QHBoxLayout()
        top_bar.addStretch(1)

        self.shot_badge = QLabel("1 / 3")
        self.shot_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.shot_badge.setMinimumSize(112, 50)
        self.shot_badge.setStyleSheet(
            "background-color: #F7E8C5; color: #6B0A16; font-size: 22px; "
            "font-weight: 900; padding: 6px 22px; border-radius: 25px; "
            "border: 3px solid #E5B34B;"
        )
        top_bar.addWidget(self.shot_badge)
        top_bar.addSpacing(18)

        self.countdown_pill = QLabel("3")
        self.countdown_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.countdown_pill.setMinimumSize(124, 58)
        self.countdown_pill.setStyleSheet(
            "background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #FFF2BE, stop:1 #E2A83B); "
            "color: #5C0813; font-size: 34px; font-weight: 900; padding: 4px 26px; "
            "border-radius: 29px; border: 3px solid #FFF8DC;"
        )
        top_bar.addWidget(self.countdown_pill)

        top_bar.addStretch(1)
        root.addLayout(top_bar)

        # Center: Framed Live View + Polaroid strip on right
        center = QHBoxLayout()
        center.setSpacing(18)

        self.live_view = FramedLiveView()
        center.addWidget(self.live_view, 4)

        self.thumb_card = QFrame()
        self.thumb_card.setFixedWidth(252)
        self.thumb_card.setStyleSheet(
            "background-color: rgba(247, 232, 197, 0.92); "
            "border: 3px solid #E5B34B; border-radius: 20px;"
        )
        self.thumb_container = QGridLayout(self.thumb_card)
        self.thumb_container.setContentsMargins(10, 12, 10, 12)
        self.thumb_container.setSpacing(8)
        center.addWidget(self.thumb_card, 1)

        root.addLayout(center, 1)

    def reset_for_session(self, total_photos: int) -> None:
        self._total_photos = total_photos
        self.shot_badge.setText(f"1 / {total_photos}")
        self.countdown_pill.setText("✦")
        self.live_view.set_flash(False)

        while self.thumb_container.count():
            item = self.thumb_container.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._thumbs.clear()

        cols = 2 if total_photos >= 5 else 1
        self.thumb_card.setFixedWidth(258 if cols == 2 else 210)
        min_h = 116 if cols == 2 else 108

        for i in range(total_photos):
            lbl = QLabel(f"✦ {i + 1} ✦")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setMinimumHeight(min_h)
            lbl.setStyleSheet(
                "background-color: #FFF9EB; color: #A66E24; "
                "border: 2px dashed #D9A441; border-radius: 12px; font-size: 15px; font-weight: 800;"
            )
            self.thumb_container.addWidget(lbl, i // cols, i % cols)
            self._thumbs.append(lbl)

    def update_frame(self, qimg: QImage) -> None:
        if qimg.isNull():
            return
        self.live_view.set_pixmap(QPixmap.fromImage(qimg))

    def on_countdown(self, shot_num: int, total: int, sec_left: int, is_initial: bool) -> None:
        self.shot_badge.setText(f"{shot_num} / {total}")
        self.countdown_pill.setText(str(sec_left))

    def on_shutter(self, shot_num: int, total: int) -> None:
        self.shot_badge.setText(f"{shot_num} / {total}")
        self.countdown_pill.setText("📸")
        self.live_view.set_flash(True)
        self._flash_timer.start(180)

    def _clear_flash(self) -> None:
        self.live_view.set_flash(False)

    def on_photo_saved(self, shot_num: int, path: str) -> None:
        idx = shot_num - 1
        if 0 <= idx < len(self._thumbs):
            pm = QPixmap(path)
            if not pm.isNull():
                lbl = self._thumbs[idx]
                lbl.setStyleSheet(
                    "background-color: #FFFFFF; border: 2px solid #D99B34; border-radius: 10px; padding: 2px;"
                )
                lbl.setPixmap(
                    pm.scaled(
                        max(96, lbl.width() - 8),
                        max(80, lbl.height() - 8),
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )

    def on_composing(self) -> None:
        self.countdown_pill.setText("✨")
