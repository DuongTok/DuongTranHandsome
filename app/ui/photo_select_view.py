"""Prom Night Photo Picker: lets guests choose their favorite 4 photos out of 6 captured shots."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


class PhotoPickCard(QPushButton):
    """Clickable cream-gold photo tile showing a captured shot and its 1..4 selection badge."""

    def __init__(self, photo_path: Path, parent=None) -> None:
        super().__init__("", parent)
        self.photo_path = photo_path
        self._order: int = 0  # 0 = unselected, 1..N = selected slot order
        self._dimmed: bool = False
        self._hovered: bool = False
        self._pm = QPixmap(str(photo_path)) if photo_path.is_file() else QPixmap()
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(210, 145)

    def set_selection_state(self, order: int, dimmed: bool = False) -> None:
        self._order = order
        self._dimmed = dimmed
        self.update()

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        rect = QRectF(5, 5, self.width() - 10, self.height() - 10)
        selected = self._order > 0

        # Soft drop shadow
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(35, 3, 7, 130))
        painter.drawRoundedRect(rect.adjusted(3, 5, 3, 5), 18, 18)

        # Cream-gold card backing
        painter.setBrush(QColor("#FFF8E7") if (selected or self._hovered) else QColor("#F3E2BE"))
        pen_color = QColor("#FFD76A") if selected else (QColor("#E5B34B") if self._hovered else QColor("#C6933A"))
        painter.setPen(QPen(pen_color, 4.5 if selected else 2.5))
        painter.drawRoundedRect(rect, 18, 18)

        # Clip inner rounded area and cover-draw the photo without distortion
        inner = rect.adjusted(7, 7, -7, -7)
        if not self._pm.isNull():
            clip = QPainterPath()
            clip.addRoundedRect(inner, 12, 12)
            painter.save()
            painter.setClipPath(clip)

            scaled = self._pm.scaled(
                int(inner.width()),
                int(inner.height()),
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            sx = (scaled.width() - inner.width()) / 2.0
            sy = (scaled.height() - inner.height()) / 2.0
            painter.drawPixmap(
                inner,
                scaled,
                QRectF(sx, sy, inner.width(), inner.height()),
            )

            if self._dimmed and not selected:
                painter.fillRect(inner, QColor(34, 4, 9, 115))
            painter.restore()

        # Golden numbered circle badge (1, 2, 3, 4) in top-right when selected
        if selected:
            bx, by, br = rect.right() - 24, rect.top() + 24, 19
            painter.setPen(QPen(QColor("#FFF9E2"), 3.0))
            painter.setBrush(QColor("#7A0D1A"))
            painter.drawEllipse(QRectF(bx - br, by - br, br * 2, br * 2))
            painter.setPen(QColor("#FFE48F"))
            font = QFont("Segoe UI", 16, QFont.Weight.Black)
            painter.setFont(font)
            painter.drawText(
                QRectF(bx - br, by - br, br * 2, br * 2),
                Qt.AlignmentFlag.AlignCenter,
                str(self._order),
            )


class PhotoSelectView(QWidget):
    """Displays all 6 captured photos in a clean 3x2 grid so guests pick their favorite 4."""

    photos_confirmed = Signal(list)  # list[Path]
    retake_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setStyleSheet("background: transparent;")
        self._photo_paths: list[Path] = []
        self._target_count: int = 4
        self._selected_indices: list[int] = []
        self._cards: list[PhotoPickCard] = []
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(138, 76, 138, 34)
        root.setSpacing(14)

        # Compact top golden counter pill (zero wordy clutter, disco balls clear!)
        top_row = QHBoxLayout()
        top_row.addStretch(1)
        self.count_pill = QLabel("0 / 4")
        self.count_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.count_pill.setMinimumSize(148, 48)
        self.count_pill.setStyleSheet(
            "background-color: #F7E8C5; color: #6B0A16; font-size: 20px; "
            "font-weight: 900; padding: 6px 26px; border-radius: 24px; "
            "border: 3px solid #E5B34B;"
        )
        top_row.addWidget(self.count_pill)
        top_row.addStretch(1)
        root.addLayout(top_row)

        # Center 3x2 photo grid
        self.grid = QGridLayout()
        self.grid.setSpacing(16)
        root.addLayout(self.grid, 1)

        # Bottom golden action row: Retake + Continue to Frame Picker
        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        btn_row.setSpacing(14)

        self.retake_btn = QPushButton("↺")
        self.retake_btn.setToolTip("Chụp lại")
        self.retake_btn.setFixedSize(60, 54)
        self.retake_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.retake_btn.setStyleSheet(
            "background-color: #F7E8C5; color: #6E0B17; font-size: 24px; font-weight: 900; "
            "border-radius: 27px; border: 3px solid #E5B34B;"
        )
        self.retake_btn.clicked.connect(self.retake_requested.emit)
        btn_row.addWidget(self.retake_btn)

        self.confirm_btn = QPushButton("CHỌN 4 ẢNH (0/4)")
        self.confirm_btn.setMinimumSize(280, 54)
        self.confirm_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.confirm_btn.setEnabled(False)
        self.confirm_btn.clicked.connect(self._on_confirm)
        btn_row.addWidget(self.confirm_btn)

        btn_row.addStretch(1)
        root.addLayout(btn_row)

    def load_photos(
        self,
        photo_paths: list[Path],
        target_count: int = 4,
        allow_retake: bool = True,
        preselected: list[Path] | None = None,
    ) -> None:
        self._photo_paths = list(photo_paths)
        self._target_count = max(1, min(target_count, len(self._photo_paths)))
        self._selected_indices.clear()
        self.retake_btn.setVisible(allow_retake)
        self.retake_btn.setEnabled(True)

        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._cards.clear()

        cols = 3 if len(self._photo_paths) >= 5 else 2
        for idx, path in enumerate(self._photo_paths):
            card = PhotoPickCard(path)
            card.clicked.connect(lambda _checked=False, i=idx: self.toggle_photo(i))
            self.grid.addWidget(card, idx // cols, idx % cols)
            self._cards.append(card)

        if preselected:
            path_to_idx = {p: i for i, p in enumerate(self._photo_paths)}
            for p in preselected:
                if p in path_to_idx and len(self._selected_indices) < self._target_count:
                    self._selected_indices.append(path_to_idx[p])

        self._refresh_ui()

    def toggle_photo(self, index: int) -> None:
        if not (0 <= index < len(self._photo_paths)):
            return
        if index in self._selected_indices:
            self._selected_indices.remove(index)
        elif len(self._selected_indices) < self._target_count:
            self._selected_indices.append(index)
        self._refresh_ui()

    def selected_photos(self) -> list[Path]:
        return [self._photo_paths[i] for i in self._selected_indices]

    def _refresh_ui(self) -> None:
        picked = len(self._selected_indices)
        full = picked == self._target_count
        order_map = {idx: pos + 1 for pos, idx in enumerate(self._selected_indices)}

        for idx, card in enumerate(self._cards):
            card.set_selection_state(order_map.get(idx, 0), dimmed=full)

        if full:
            self.count_pill.setText(f"✦  {picked} / {self._target_count}  ✦")
            self.count_pill.setStyleSheet(
                "background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #FFF2BE, stop:1 #E2A83B); "
                "color: #540710; font-size: 20px; font-weight: 900; padding: 6px 26px; "
                "border-radius: 24px; border: 3px solid #FFF9E2;"
            )
            self.confirm_btn.setEnabled(True)
            self.confirm_btn.setText("✦  CHỌN KHUNG  ✦")
            self.confirm_btn.setStyleSheet(
                "background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #FFF0B8, stop:1 #DDA032); "
                "color: #540710; font-size: 19px; font-weight: 900; border-radius: 27px; "
                "padding: 10px 30px; border: 3px solid #FFF9E2;"
            )
        else:
            self.count_pill.setText(f"{picked} / {self._target_count}")
            self.count_pill.setStyleSheet(
                "background-color: #F7E8C5; color: #6B0A16; font-size: 20px; "
                "font-weight: 900; padding: 6px 26px; border-radius: 24px; "
                "border: 3px solid #E5B34B;"
            )
            self.confirm_btn.setEnabled(False)
            self.confirm_btn.setText(f"CHỌN {self._target_count} ẢNH ({picked}/{self._target_count})")
            self.confirm_btn.setStyleSheet(
                "background-color: rgba(247, 232, 197, 0.55); color: rgba(90, 12, 22, 0.65); "
                "font-size: 17px; font-weight: 800; border-radius: 27px; "
                "padding: 10px 26px; border: 2px solid rgba(229, 179, 75, 0.55);"
            )

    def _on_confirm(self) -> None:
        if len(self._selected_indices) != self._target_count:
            return
        self.photos_confirmed.emit(self.selected_photos())
