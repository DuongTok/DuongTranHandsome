"""Commercial Digital Photobooth stylesheet and image conversion utilities."""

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


def build_stylesheet(primary_dark: str = "#0B192C", accent: str = "#0EA5E9") -> str:
    return f"""
    QMainWindow, QWidget#RootWidget {{
        background-color: {primary_dark};
        color: #F8FAFC;
        font-family: "Segoe UI", Arial, sans-serif;
    }}
    QLabel {{
        color: #F8FAFC;
    }}
    QFrame#Card {{
        background-color: rgba(255, 255, 255, 0.06);
        border: 1px solid rgba(125, 211, 252, 0.22);
        border-radius: 18px;
    }}
    QFrame#SoftPanel {{
        background-color: rgba(15, 23, 42, 0.72);
        border: 1px solid rgba(56, 189, 248, 0.22);
        border-radius: 14px;
    }}
    QFrame#WhiteCard {{
        background-color: #FFFFFF;
        color: #0B192C;
        border-radius: 22px;
    }}
    QPushButton#StartButton {{
        background-color: {accent};
        color: #FFFFFF;
        font-size: 26px;
        font-weight: 800;
        border-radius: 22px;
        padding: 20px 36px;
        border: 3px solid #7DD3FC;
    }}
    QPushButton#StartButton:hover {{
        background-color: #38BDF8;
    }}
    QPushButton#StartButton:pressed {{
        background-color: #0284C7;
    }}
    QPushButton#StartButton:disabled {{
        background-color: #334155;
        color: #94A3B8;
        border-color: #475569;
    }}
    QPushButton#ShutterButton {{
        background-color: #FFFFFF;
        border-radius: 41px;
        border: none;
    }}
    QPushButton#ShutterButton:hover {{
        background-color: #BAE6FD;
    }}
    QPushButton#ShutterButton:pressed {{
        background-color: {accent};
    }}
    QPushButton#ShutterButton:disabled {{
        background-color: #475569;
    }}
    QPushButton#SecondaryButton {{
        background-color: rgba(255, 255, 255, 0.11);
        color: #E0F2FE;
        font-size: 14px;
        font-weight: 600;
        border-radius: 11px;
        padding: 9px 16px;
        border: 1px solid rgba(125, 211, 252, 0.28);
    }}
    QPushButton#SecondaryButton:hover {{
        background-color: rgba(56, 189, 248, 0.24);
    }}
    QPushButton#SecondaryButton:disabled {{
        background-color: rgba(51, 65, 85, 0.45);
        color: #64748B;
        border-color: rgba(71, 85, 105, 0.4);
    }}
    QPushButton#PrimaryButton {{
        background-color: {accent};
        color: #FFFFFF;
        font-size: 14px;
        font-weight: 700;
        border-radius: 11px;
        padding: 10px 20px;
        border: none;
    }}
    QPushButton#PrimaryButton:hover {{
        background-color: #38BDF8;
    }}
    QPushButton#PrimaryButton:disabled {{
        background-color: #334155;
        color: #94A3B8;
    }}
    QPushButton#DangerButton {{
        background-color: #DC2626;
        color: #FFFFFF;
        font-size: 14px;
        font-weight: 700;
        border-radius: 11px;
        padding: 10px 18px;
        border: none;
    }}
    QPushButton#DangerButton:hover {{
        background-color: #EF4444;
    }}
    QTabWidget::pane {{
        border: 1px solid rgba(125, 211, 252, 0.24);
        border-radius: 14px;
        background-color: rgba(15, 23, 42, 0.55);
        padding: 12px;
    }}
    QTabBar::tab {{
        background-color: rgba(255, 255, 255, 0.08);
        color: #CBD5E1;
        padding: 10px 18px;
        margin-right: 6px;
        border-top-left-radius: 10px;
        border-top-right-radius: 10px;
        font-weight: 600;
    }}
    QTabBar::tab:selected {{
        background-color: {accent};
        color: #FFFFFF;
    }}
    QLineEdit, QSpinBox, QComboBox {{
        background-color: #0F172A;
        color: #F8FAFC;
        border: 1px solid #334155;
        border-radius: 8px;
        padding: 7px 12px;
        font-size: 14px;
        min-height: 22px;
    }}
    QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{
        border-color: {accent};
    }}
    QComboBox QAbstractItemView {{
        background-color: #0F172A;
        color: #F8FAFC;
        selection-background-color: {accent};
        border: 1px solid #334155;
    }}
    QSpinBox::up-button, QSpinBox::down-button {{
        background-color: #1E293B;
        border-left: 1px solid #334155;
        width: 22px;
    }}
    QSpinBox::up-button:hover, QSpinBox::down-button:hover {{
        background-color: {accent};
    }}
    QCheckBox {{
        color: #E2E8F0;
        font-size: 14px;
        spacing: 8px;
    }}
    QTableWidget {{
        background-color: #0F172A;
        color: #F1F5F9;
        gridline-color: #1E293B;
        border: 1px solid #334155;
        border-radius: 10px;
        alternate-background-color: #131F36;
    }}
    QHeaderView::section {{
        background-color: #1E293B;
        color: #7DD3FC;
        padding: 8px;
        font-weight: 700;
        border: none;
    }}
    """
