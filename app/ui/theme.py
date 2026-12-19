"""Bright Ruby Velvet & Champagne Gold stylesheet for Prom Night Admin & dialogs."""

from __future__ import annotations

import numpy as np
from PySide6.QtGui import QImage, QPixmap


def rgb_array_to_qimage(rgb: np.ndarray) -> QImage:
    """Convert an RGB uint8 numpy array (H, W, 3) to a detached QImage."""
    if not rgb.flags["C_CONTIGUOUS"]:
        rgb = np.ascontiguousarray(rgb)
    h, w, ch = rgb.shape
    bytes_per_line = ch * w
    qimg = QImage(rgb.data, w, h, bytes_per_line, QImage.Format.Format_RGB888)
    return qimg.copy()


def rgb_array_to_pixmap(rgb: np.ndarray) -> QPixmap:
    return QPixmap.fromImage(rgb_array_to_qimage(rgb))


def build_stylesheet(primary_dark: str = "#6B0A16", accent: str = "#E5B34B") -> str:
    return f"""
    QWidget#RootWidget {{
        background: qlineargradient(
            x1: 0, y1: 0, x2: 0, y2: 1,
            stop: 0 #8F1020,
            stop: 0.55 #6B0A16,
            stop: 1 #47050D
        );
        color: #FFF7E6;
        font-family: "Segoe UI", Georgia, sans-serif;
    }}
    QLabel {{
        color: #FFF7E6;
    }}
    QFrame#Card {{
        background-color: rgba(68, 7, 15, 0.72);
        border: 2px solid rgba(242, 201, 107, 0.65);
        border-radius: 18px;
    }}
    QFrame#SoftPanel {{
        background-color: rgba(84, 10, 20, 0.76);
        border: 1px solid rgba(242, 201, 107, 0.45);
        border-radius: 14px;
    }}
    QPushButton#SecondaryButton {{
        background-color: rgba(255, 245, 220, 0.16);
        color: #FFF7E6;
        font-size: 14px;
        font-weight: 700;
        border-radius: 12px;
        padding: 9px 16px;
        border: 1px solid rgba(242, 201, 107, 0.65);
    }}
    QPushButton#SecondaryButton:hover {{
        background-color: rgba(242, 201, 107, 0.32);
    }}
    QPushButton#PrimaryButton {{
        background: qlineargradient(
            x1: 0, y1: 0, x2: 1, y2: 1,
            stop: 0 #FCE299,
            stop: 1 #DDA032
        );
        color: #4D060F;
        font-size: 14px;
        font-weight: 900;
        border-radius: 12px;
        padding: 10px 22px;
        border: 1px solid #FFF7DA;
    }}
    QPushButton#PrimaryButton:hover {{
        background: qlineargradient(
            x1: 0, y1: 0, x2: 1, y2: 1,
            stop: 0 #FFF1BE,
            stop: 1 #EAB54B
        );
    }}
    QPushButton#DangerButton {{
        background-color: #B41529;
        color: #FFF7E6;
        font-size: 14px;
        font-weight: 700;
        border-radius: 12px;
        padding: 10px 18px;
        border: 1px solid #F6D582;
    }}
    QTabWidget::pane {{
        border: 2px solid rgba(242, 201, 107, 0.55);
        border-radius: 14px;
        background-color: rgba(60, 6, 13, 0.68);
        padding: 12px;
    }}
    QTabBar::tab {{
        background-color: rgba(255, 245, 220, 0.14);
        color: #FBECC9;
        padding: 10px 18px;
        margin-right: 6px;
        border-top-left-radius: 10px;
        border-top-right-radius: 10px;
        font-weight: 700;
    }}
    QTabBar::tab:selected {{
        background: qlineargradient(
            x1: 0, y1: 0, x2: 1, y2: 0,
            stop: 0 #FCE299,
            stop: 1 #DDA032
        );
        color: #4D060F;
    }}
    QLineEdit, QSpinBox, QComboBox {{
        background-color: #4A0710;
        color: #FFF8EA;
        border: 1px solid rgba(242, 201, 107, 0.58);
        border-radius: 8px;
        padding: 7px 12px;
        font-size: 14px;
        min-height: 22px;
    }}
    QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{
        border: 2px solid #FFE394;
    }}
    QComboBox QAbstractItemView {{
        background-color: #540812;
        color: #FFF8EA;
        selection-background-color: #E5B34B;
        selection-color: #4D060F;
        border: 1px solid {accent};
    }}
    QSpinBox::up-button, QSpinBox::down-button {{
        background-color: #6B0C18;
        border-left: 1px solid rgba(242, 201, 107, 0.45);
        width: 22px;
    }}
    QSpinBox::up-button:hover, QSpinBox::down-button:hover {{
        background-color: {accent};
    }}
    QCheckBox {{
        color: #FFF7E6;
        font-size: 14px;
        spacing: 8px;
    }}
    QTableWidget {{
        background-color: #48060F;
        color: #FFF8EA;
        gridline-color: #70121E;
        border: 1px solid rgba(242, 201, 107, 0.5);
        border-radius: 10px;
        alternate-background-color: #580914;
    }}
    QHeaderView::section {{
        background-color: #7D0F1D;
        color: #FCE299;
        padding: 8px;
        font-weight: 800;
        border: none;
    }}
    """
