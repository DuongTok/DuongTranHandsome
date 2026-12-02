"""Automated multi-shot capture view with countdown overlay, pose hints, and flash."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

POSE_HINTS = [
    "Cười thật tươi nhìn vào ống kính!",
    "Giơ tay chữ V hoặc tạo dáng dễ thương!",
    "Tạo dáng tương tác cùng bạn bè bên cạnh!",
    "Tấm cuối cùng — tạo dáng thật ngầu nào!",
]


class CaptureView(QWidget):
    """Displays live view, PHOTO X/N indicator, countdown, shutter flash, and thumbnails."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._total_photos = 4
        self._thumbs: list[QLabel] = []
        self._flash_timer = QTimer(self)
        self._flash_timer.setSingleShot(True)
        self._flash_timer.timeout.connect(self._clear_flash)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 18, 24, 20)
        root.setSpacing(14)

        # Top status bar
        top_bar = QHBoxLayout()
        self.shot_badge = QLabel("PHOTO 1/4")
        self.shot_badge.setStyleSheet(
            "background-color: #0EA5E9; color: #FFFFFF; font-size: 22px; "
            "font-weight: 900; padding: 10px 24px; border-radius: 16px;"
        )
        top_bar.addWidget(self.shot_badge)

        self.pose_label = QLabel("Chuẩn bị tạo dáng...")
        self.pose_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pose_label.setStyleSheet("font-size: 20px; font-weight: 700; color: #BAE6FD;")
        top_bar.addWidget(self.pose_label, 1)

        self.countdown_pill = QLabel("3")
        self.countdown_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.countdown_pill.setMinimumWidth(140)
        self.countdown_pill.setStyleSheet(
            "background-color: #FFFFFF; color: #0B192C; font-size: 32px; "
            "font-weight: 900; padding: 6px 20px; border-radius: 16px;"
        )
        top_bar.addWidget(self.countdown_pill)
        root.addLayout(top_bar)

        # Main live preview + thumbnail strip
        center = QHBoxLayout()
        center.setSpacing(18)

        self.preview_frame = QFrame()
        self.preview_frame.setObjectName("Card")
        pv_layout = QVBoxLayout(self.preview_frame)
        pv_layout.setContentsMargins(12, 12, 12, 12)

        self.live_label = QLabel()
        self.live_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.live_label.setMinimumSize(760, 460)
        self.live_label.setStyleSheet("background-color: #050B14; border-radius: 14px;")
        pv_layout.addWidget(self.live_label, 1)

        self.big_overlay_label = QLabel("")
        self.big_overlay_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.big_overlay_label.setStyleSheet(
            "font-size: 30px; font-weight: 900; color: #FACC15; padding: 6px;"
        )
        pv_layout.addWidget(self.big_overlay_label)
        center.addWidget(self.preview_frame, 4)

        # Thumbnail sidebar
        thumb_card = QFrame()
        thumb_card.setObjectName("Card")
        thumb_card.setFixedWidth(240)
        self.thumb_layout = QVBoxLayout(thumb_card)
        self.thumb_layout.setContentsMargins(12, 12, 12, 12)
        self.thumb_layout.setSpacing(10)
        thumb_title = QLabel("ẢNH ĐÃ CHỤP")
        thumb_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        thumb_title.setStyleSheet("font-size: 14px; font-weight: 800; color: #7DD3FC;")
        self.thumb_layout.addWidget(thumb_title)
        self.thumb_container = QVBoxLayout()
        self.thumb_container.setSpacing(8)
        self.thumb_layout.addLayout(self.thumb_container, 1)
        center.addWidget(thumb_card, 1)

        root.addLayout(center, 1)

    def reset_for_session(self, total_photos: int) -> None:
        self._total_photos = total_photos
        self.shot_badge.setText(f"PHOTO 1/{total_photos}")
        self.pose_label.setText(POSE_HINTS[0])
        self.countdown_pill.setText("...")
        self.big_overlay_label.setText("CHUẨN BỊ CHỤP!")
        self.preview_frame.setStyleSheet("")

        while self.thumb_container.count():
            item = self.thumb_container.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._thumbs.clear()

        for i in range(total_photos):
            lbl = QLabel(f"Ảnh {i + 1}")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setMinimumHeight(90)
            lbl.setStyleSheet(
                "background-color: rgba(15, 23, 42, 0.8); color: #64748B; "
                "border: 2px dashed #334155; border-radius: 10px; font-weight: 700;"
            )
            self.thumb_container.addWidget(lbl)
            self._thumbs.append(lbl)

    def update_frame(self, qimg: QImage) -> None:
        if qimg.isNull():
            return
        pm = QPixmap.fromImage(qimg).scaled(
            self.live_label.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.live_label.setPixmap(pm)

    def on_countdown(self, shot_num: int, total: int, sec_left: int, is_initial: bool) -> None:
        self.shot_badge.setText(f"PHOTO {shot_num}/{total}")
        hint = POSE_HINTS[(shot_num - 1) % len(POSE_HINTS)]
        self.pose_label.setText(hint)
        self.countdown_pill.setText(str(sec_left))
        if is_initial:
            self.big_overlay_label.setText(f"ĐẾM NGƯỢC: {sec_left}")
        else:
            self.big_overlay_label.setText(f"ẢNH TIẾP THEO ({shot_num}/{total}) TRONG {sec_left}s")

    def on_shutter(self, shot_num: int, total: int) -> None:
        self.shot_badge.setText(f"PHOTO {shot_num}/{total}")
        self.countdown_pill.setText("CHỤP!")
        self.big_overlay_label.setText("📸 CHỤP!")
        self.preview_frame.setStyleSheet("background-color: #FFFFFF; border-radius: 18px;")
        self._flash_timer.start(180)

    def _clear_flash(self) -> None:
        self.preview_frame.setStyleSheet("")

    def on_photo_saved(self, shot_num: int, path: str) -> None:
        idx = shot_num - 1
        if 0 <= idx < len(self._thumbs):
            pm = QPixmap(path)
            if not pm.isNull():
                lbl = self._thumbs[idx]
                lbl.setStyleSheet(
                    "background-color: #0F172A; border: 2px solid #38BDF8; border-radius: 10px;"
                )
                lbl.setPixmap(
                    pm.scaled(
                        max(160, lbl.width() - 8),
                        max(86, lbl.height() - 8),
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )

    def on_composing(self) -> None:
        self.countdown_pill.setText("✨")
        self.pose_label.setText("Đang ghép ảnh vào template và tạo mã QR riêng...")
        self.big_overlay_label.setText("ĐANG XỬ LÝ ẢNH...")
