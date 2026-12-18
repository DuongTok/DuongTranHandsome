"""Interactive post-capture Frame Picker view so guests choose their frame before QR generation."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.core.config import AppConfig
from app.core.models import TemplateConfig
from app.imaging.compositor import PhotoCompositor
from app.ui.theme import rgb_array_to_pixmap


class FrameSelectView(QWidget):
    """Lets guests preview their 4 captured photos across all available frames and confirm."""

    frame_confirmed = Signal(str)  # selected template_id
    retake_requested = Signal()

    def __init__(self, compositor: PhotoCompositor, parent=None) -> None:
        super().__init__(parent)
        self.compositor = compositor
        self._photo_paths: list[Path] = []
        self._templates: dict[str, TemplateConfig] = {}
        self._config: AppConfig | None = None
        self._selected_id: str = ""
        self._card_buttons: dict[str, QPushButton] = {}
        self._preview_cache: dict[str, QPixmap] = {}
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 20, 26, 22)
        root.setSpacing(16)

        header = QHBoxLayout()
        title = QLabel("🎨 CHỌN KHUNG ẢNH CỦA BẠN")
        title.setStyleSheet("font-size: 25px; font-weight: 900; color: #FFFFFF;")
        header.addWidget(title, 1)

        self.status_pill = QLabel("Chạm vào khung bên phải để xem trước")
        self.status_pill.setStyleSheet(
            "background-color: rgba(14, 165, 233, 0.2); color: #7DD3FC; "
            "padding: 8px 16px; border-radius: 14px; font-weight: 700; font-size: 13px;"
        )
        header.addWidget(self.status_pill)
        root.addLayout(header)

        body = QHBoxLayout()
        body.setSpacing(22)

        # Left: Live preview of captured photos in selected frame
        preview_card = QFrame()
        preview_card.setObjectName("Card")
        pl = QVBoxLayout(preview_card)
        pl.setContentsMargins(16, 16, 16, 16)
        self.preview_label = QLabel("Đang tạo xem trước khung ảnh...")
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_label.setMinimumSize(460, 440)
        pl.addWidget(self.preview_label, 1)
        body.addWidget(preview_card, 3)

        # Right: Scrollable grid of frames + Confirm button
        right_card = QFrame()
        right_card.setObjectName("Card")
        right_card.setMinimumWidth(420)
        rl = QVBoxLayout(right_card)
        rl.setContentsMargins(18, 18, 18, 18)
        rl.setSpacing(14)

        pick_lbl = QLabel("Danh sách khung ảnh:")
        pick_lbl.setStyleSheet("font-size: 16px; font-weight: 800; color: #BAE6FD;")
        rl.addWidget(pick_lbl)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("background: transparent;")

        self.grid_host = QWidget()
        self.grid_host.setStyleSheet("background: transparent;")
        self.grid_layout = QGridLayout(self.grid_host)
        self.grid_layout.setSpacing(12)
        self.grid_layout.setContentsMargins(2, 2, 2, 2)
        scroll.setWidget(self.grid_host)
        rl.addWidget(scroll, 1)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)

        self.retake_btn = QPushButton("↺ Chụp lại")
        self.retake_btn.setObjectName("DangerButton")
        self.retake_btn.setMinimumHeight(56)
        self.retake_btn.clicked.connect(self.retake_requested.emit)
        btn_row.addWidget(self.retake_btn)

        self.confirm_btn = QPushButton("✨ XÁC NHẬN && TẠO MÃ QR")
        self.confirm_btn.setObjectName("PrimaryButton")
        self.confirm_btn.setMinimumHeight(56)
        self.confirm_btn.setStyleSheet(
            "background-color: #0EA5E9; color: #FFFFFF; font-size: 17px; "
            "font-weight: 900; border-radius: 14px; padding: 12px 24px;"
        )
        self.confirm_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.confirm_btn.clicked.connect(self._on_confirm)
        btn_row.addWidget(self.confirm_btn, 1)

        rl.addLayout(btn_row)
        body.addWidget(right_card, 2)
        root.addLayout(body, 1)

    def load_session_photos(
        self,
        photo_paths: list[Path],
        templates: dict[str, TemplateConfig],
        config: AppConfig,
    ) -> None:
        self._photo_paths = photo_paths
        self._templates = templates
        self._config = config
        self._preview_cache.clear()
        self.retake_btn.setVisible(config.capture.allow_retake)
        self.confirm_btn.setEnabled(True)
        self.confirm_btn.setText("✨ XÁC NHẬN && TẠO MÃ QR")

        # Rebuild frame option buttons
        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._card_buttons.clear()

        for idx, (tid, tpl) in enumerate(templates.items()):
            btn = QPushButton(f"{tpl.name}\n({tpl.canvas_width}×{tpl.canvas_height})")
            btn.setCheckable(True)
            btn.setMinimumHeight(92)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, t_id=tid: self.select_template(t_id))
            r, c = divmod(idx, 2)
            self.grid_layout.addWidget(btn, r, c)
            self._card_buttons[tid] = btn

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
            is_sel = tid == template_id
            btn.setChecked(is_sel)
            if is_sel:
                btn.setStyleSheet(
                    "background-color: rgba(14, 165, 233, 0.35); color: #FFFFFF; "
                    "border: 3px solid #38BDF8; border-radius: 14px; "
                    "font-size: 13px; font-weight: 800; padding: 10px;"
                )
            else:
                btn.setStyleSheet(
                    "background-color: rgba(15, 23, 42, 0.78); color: #CBD5E1; "
                    "border: 1px solid #334155; border-radius: 14px; "
                    "font-size: 13px; font-weight: 600; padding: 10px;"
                )

        tpl = self._templates[template_id]
        self.status_pill.setText(f"Đang xem: {tpl.name}")
        self._render_preview(template_id)

    def _render_preview(self, template_id: str) -> None:
        if template_id in self._preview_cache:
            pm = self._preview_cache[template_id]
        else:
            assert self._config is not None
            tpl = self._templates[template_id]
            logo_file = self._config.resolve_path(self._config.logo_path)
            pil_img = self.compositor.render_image(
                photo_paths=self._photo_paths,
                template=tpl,
                event_name=self._config.event_name,
                event_date=self._config.effective_event_date(),
                logo_path=logo_file if logo_file.is_file() else None,
                preview_max_dim=780,
            )
            pm = rgb_array_to_pixmap(np.asarray(pil_img, dtype=np.uint8))
            self._preview_cache[template_id] = pm

        self.preview_label.setPixmap(
            pm.scaled(
                540,
                560,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    def set_finalizing_state(self) -> None:
        self.confirm_btn.setEnabled(False)
        self.retake_btn.setEnabled(False)
        self.confirm_btn.setText("⏳ Đang xuất ảnh && tạo mã QR...")
        self.status_pill.setText("Đang ghép ảnh chất lượng cao và tạo mã QR...")

    def _on_confirm(self) -> None:
        if not self._selected_id:
            return
        self.set_finalizing_state()
        self.frame_confirmed.emit(self._selected_id)
