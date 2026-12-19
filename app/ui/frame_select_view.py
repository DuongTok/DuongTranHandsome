"""Visual Prom Night Frame Picker: 4 Prom frames (2 vertical + 2 landscape) with dynamic live preview."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.core.config import AppConfig
from app.core.models import TemplateConfig
from app.imaging.compositor import PhotoCompositor
from app.ui.theme import rgb_array_to_pixmap


class VisualFrameCard(QPushButton):
    """Vintage-cream card displaying the full Prom frame artwork (vertical or landscape) with zero text clutter."""

    def __init__(self, overlay_path: str | None, parent=None) -> None:
        super().__init__("", parent)
        self.setCheckable(True)
        self.setFixedSize(218, 198)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._pm = QPixmap(overlay_path) if (overlay_path and Path(overlay_path).is_file()) else QPixmap()
        self._hovered = False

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
        selected = self.isChecked()

        # Soft shadow
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(40, 3, 8, 120))
        painter.drawRoundedRect(rect.adjusted(3, 5, 3, 5), 18, 18)

        # Bright cream card backing
        painter.setBrush(QColor("#FFF8E7") if (selected or self._hovered) else QColor("#F3E2BE"))
        pen_color = QColor("#FFD76A") if selected else (QColor("#E5B34B") if self._hovered else QColor("#C6933A"))
        painter.setPen(QPen(pen_color, 4.5 if selected else 2.5))
        painter.drawRoundedRect(rect, 18, 18)

        # Draw frame artwork centered (vertical strips stand tall, landscape frames span wide)
        inner = rect.adjusted(10, 10, -10, -10)
        if not self._pm.isNull():
            scaled = self._pm.scaled(
                int(inner.width()),
                int(inner.height()),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            px = inner.x() + (inner.width() - scaled.width()) / 2.0
            py = inner.y() + (inner.height() - scaled.height()) / 2.0
            painter.drawPixmap(int(px), int(py), scaled)

        # Cute gold check badge in top-right when selected
        if selected:
            bx, by, br = rect.right() - 20, rect.top() + 20, 15
            painter.setPen(QPen(QColor("#FFF8DC"), 2.5))
            painter.setBrush(QColor("#7A0D1A"))
            painter.drawEllipse(QRectF(bx - br, by - br, br * 2, br * 2))
            painter.setPen(QColor("#FFE48F"))
            font = QFont("Segoe UI", 13, QFont.Weight.Bold)
            painter.setFont(font)
            painter.drawText(QRectF(bx - br, by - br, br * 2, br * 2), Qt.AlignmentFlag.AlignCenter, "✓")


class FrameSelectView(QWidget):
    """Lets guests preview their chosen 4 photos in 4 Prom frames (2 vertical + 2 landscape) and confirm."""

    frame_confirmed = Signal(str)
    retake_requested = Signal()
    back_to_photos_requested = Signal()

    def __init__(self, compositor: PhotoCompositor, parent=None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setStyleSheet("background: transparent;")
        self.compositor = compositor
        self._photo_paths: list[Path] = []
        self._templates: dict[str, TemplateConfig] = {}
        self._config: AppConfig | None = None
        self._selected_id: str = ""
        self._card_buttons: dict[str, QPushButton] = {}
        self._preview_cache: dict[str, QPixmap] = {}
        self._build_ui()

    def _build_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(138, 82, 138, 38)
        root.setSpacing(32)
        root.addStretch(1)

        # Left: Dynamic cream-gold preview card adapting cleanly to portrait strips & landscape 2x2 frames
        left_col = QVBoxLayout()
        left_col.addStretch(1)
        self.preview_wrap = QFrame()
        self.preview_wrap.setStyleSheet(
            "background-color: rgba(247, 232, 197, 0.96); "
            "border: 4px solid #E8B74B; border-radius: 22px;"
        )
        pl = QVBoxLayout(self.preview_wrap)
        pl.setContentsMargins(12, 12, 12, 12)
        self.preview_label = QLabel()
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_label.setStyleSheet("border: none; background: transparent;")
        pl.addWidget(self.preview_label, 1)
        left_col.addWidget(self.preview_wrap, 0, Qt.AlignmentFlag.AlignCenter)
        left_col.addStretch(1)
        root.addLayout(left_col)

        # Right: 2x2 visual Prom frame cards grid + clean golden action buttons
        right_col = QVBoxLayout()
        right_col.setSpacing(20)
        right_col.addStretch(1)

        self.cards_grid = QGridLayout()
        self.cards_grid.setSpacing(16)
        self.cards_grid.setAlignment(Qt.AlignmentFlag.AlignCenter)
        right_col.addLayout(self.cards_grid)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)
        btn_row.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.back_photos_btn = QPushButton("←")
        self.back_photos_btn.setToolTip("Chọn lại ảnh")
        self.back_photos_btn.setFixedSize(58, 54)
        self.back_photos_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.back_photos_btn.setStyleSheet(
            "background-color: #F7E8C5; color: #6E0B17; font-size: 24px; font-weight: 900; "
            "border-radius: 27px; border: 3px solid #E5B34B;"
        )
        self.back_photos_btn.clicked.connect(self.back_to_photos_requested.emit)
        self.back_photos_btn.setVisible(False)
        btn_row.addWidget(self.back_photos_btn)

        self.retake_btn = QPushButton("↺")
        self.retake_btn.setToolTip("Chụp lại")
        self.retake_btn.setFixedSize(58, 54)
        self.retake_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.retake_btn.setStyleSheet(
            "background-color: #F7E8C5; color: #6E0B17; font-size: 24px; font-weight: 900; "
            "border-radius: 27px; border: 3px solid #E5B34B;"
        )
        self.retake_btn.clicked.connect(self.retake_requested.emit)
        btn_row.addWidget(self.retake_btn)

        self.confirm_btn = QPushButton("✦  TẠO MÃ QR  ✦")
        self.confirm_btn.setMinimumSize(250, 54)
        self.confirm_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.confirm_btn.setStyleSheet(
            "background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #FFF0B8, stop:1 #DDA032); "
            "color: #540710; font-size: 18px; font-weight: 900; border-radius: 27px; "
            "padding: 10px 28px; border: 3px solid #FFF9E2;"
        )
        self.confirm_btn.clicked.connect(self._on_confirm)
        btn_row.addWidget(self.confirm_btn)

        right_col.addLayout(btn_row)
        right_col.addStretch(1)
        root.addLayout(right_col)
        root.addStretch(1)

    def load_session_photos(
        self,
        photo_paths: list[Path],
        templates: dict[str, TemplateConfig],
        config: AppConfig,
        can_reselect_photos: bool = False,
    ) -> None:
        self._photo_paths = list(photo_paths)
        self._templates = templates
        self._config = config
        self._preview_cache.clear()
        self.back_photos_btn.setVisible(can_reselect_photos)
        self.back_photos_btn.setEnabled(True)
        self.retake_btn.setVisible(config.capture.allow_retake)
        self.retake_btn.setEnabled(True)
        self.confirm_btn.setEnabled(True)
        self.confirm_btn.setText("✦  TẠO MÃ QR  ✦")

        while self.cards_grid.count():
            item = self.cards_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._card_buttons.clear()

        for idx, (tid, tpl) in enumerate(templates.items()):
            card = VisualFrameCard(tpl.overlay_path)
            card.setToolTip(tpl.name)
            card.clicked.connect(lambda _checked=False, t_id=tid: self.select_template(t_id))
            self.cards_grid.addWidget(card, idx // 2, idx % 2)
            self._card_buttons[tid] = card

        default_id = (
            config.active_template_id
            if config.active_template_id in templates
            else next(iter(templates.keys()))
        )
        self.select_template(default_id)

    def select_template(self, template_id: str) -> None:
        if template_id not in self._templates or self._config is None:
            return
        self._selected_id = template_id

        for tid, btn in self._card_buttons.items():
            btn.setChecked(tid == template_id)
            btn.update()

        self._render_preview(template_id)

    def _render_preview(self, template_id: str) -> None:
        assert self._config is not None
        tpl = self._templates[template_id]
        if template_id in self._preview_cache:
            pm = self._preview_cache[template_id]
        else:
            logo_file = self._config.resolve_path(self._config.logo_path)
            pil_img = self.compositor.render_image(
                photo_paths=self._photo_paths,
                template=tpl,
                event_name=self._config.event_name,
                event_date=self._config.effective_event_date(),
                logo_path=logo_file if logo_file.is_file() else None,
                preview_max_dim=840,
            )
            pm = rgb_array_to_pixmap(np.asarray(pil_img, dtype=np.uint8))
            self._preview_cache[template_id] = pm

        if tpl.canvas_width > tpl.canvas_height:
            # Landscape 2x2 rectangular frame
            scaled = pm.scaled(
                460,
                340,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        else:
            # Vertical 1:3 photostrip
            scaled = pm.scaled(
                220,
                510,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )

        self.preview_label.setPixmap(scaled)
        self.preview_wrap.adjustSize()

    def set_finalizing_state(self) -> None:
        self.confirm_btn.setEnabled(False)
        self.retake_btn.setEnabled(False)
        self.back_photos_btn.setEnabled(False)
        self.confirm_btn.setText("⏳ Đang tạo QR...")

    def _on_confirm(self) -> None:
        if not self._selected_id:
            return
        self.set_finalizing_state()
        self.frame_confirmed.emit(self._selected_id)
