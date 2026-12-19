"""Custom QPainter widgets for The Last Dance Prom Night UI (backdrop, shutter, framed Live View)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtWidgets import QPushButton, QStackedWidget, QWidget

from app.core.config import get_project_root


class PromBackdropStack(QStackedWidget):
    """QStackedWidget that paints the bright Prom Night velvet-curtain & disco backdrop behind all pages."""

    def __init__(self, bg_path: Path | None = None, parent=None) -> None:
        super().__init__(parent)
        resolved = bg_path or (get_project_root() / "assets" / "prom_bg.jpg")
        self._bg_pixmap = QPixmap(str(resolved)) if resolved.is_file() else QPixmap()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        rect = self.rect()
        if not self._bg_pixmap.isNull():
            painter.drawPixmap(rect, self._bg_pixmap)
        else:
            grad = QLinearGradient(0, 0, 0, rect.height())
            grad.setColorAt(0.0, QColor("#9A1222"))
            grad.setColorAt(0.5, QColor("#6E0A16"))
            grad.setColorAt(1.0, QColor("#4A050D"))
            painter.fillRect(rect, grad)
        super().paintEvent(event)


class CircularShutterButton(QPushButton):
    """Mathematically perfect circular champagne-gold & pearl camera shutter button via QPainter."""

    def __init__(self, parent=None) -> None:
        super().__init__("", parent)
        self.setFixedSize(112, 112)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFlat(True)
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

        w, h = self.width(), self.height()
        cx, cy = w / 2.0, h / 2.0

        # 1. Soft warm golden aura glow
        glow = QRadialGradient(cx, cy, w * 0.5)
        if self.isEnabled():
            glow.setColorAt(0.65, QColor(255, 226, 138, 120 if self._hovered else 75))
            glow.setColorAt(1.0, QColor(255, 215, 110, 0))
        else:
            glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(glow))
        painter.drawEllipse(QPointF(cx, cy), w * 0.49, h * 0.49)

        # 2. Metallic champagne-gold outer ring
        outer_r = w * 0.43
        ring_grad = QLinearGradient(cx - outer_r, cy - outer_r, cx + outer_r, cy + outer_r)
        if self.isEnabled():
            ring_grad.setColorAt(0.0, QColor("#FFF3C4"))
            ring_grad.setColorAt(0.5, QColor("#E8B74B"))
            ring_grad.setColorAt(1.0, QColor("#B87A1E"))
        else:
            ring_grad.setColorAt(0.0, QColor("#BFA992"))
            ring_grad.setColorAt(1.0, QColor("#785F52"))
        painter.setPen(QPen(QBrush(ring_grad), 4.5))
        painter.setBrush(QColor(82, 8, 18, 220))
        painter.drawEllipse(QPointF(cx, cy), outer_r, outer_r)

        # 3. Inner glossy pearl-ivory shutter circle
        inner_r = w * (0.335 if self.isDown() else (0.365 if self._hovered else 0.355))
        fill_grad = QRadialGradient(cx - inner_r * 0.28, cy - inner_r * 0.3, inner_r * 1.4)
        if not self.isEnabled():
            fill_grad.setColorAt(0.0, QColor("#B9A49A"))
            fill_grad.setColorAt(1.0, QColor("#7E6660"))
        elif self.isDown():
            fill_grad.setColorAt(0.0, QColor("#FCE39B"))
            fill_grad.setColorAt(1.0, QColor("#D5962C"))
        elif self._hovered:
            fill_grad.setColorAt(0.0, QColor("#FFFFFF"))
            fill_grad.setColorAt(0.75, QColor("#FFF4D4"))
            fill_grad.setColorAt(1.0, QColor("#F3CE75"))
        else:
            fill_grad.setColorAt(0.0, QColor("#FFFDF6"))
            fill_grad.setColorAt(0.72, QColor("#FBECC7"))
            fill_grad.setColorAt(1.0, QColor("#E9BA53"))

        painter.setPen(QPen(QColor("#FFF8E1"), 1.5))
        painter.setBrush(QBrush(fill_grad))
        painter.drawEllipse(QPointF(cx, cy), inner_r, inner_r)

        # 4. Cute minimalist crimson-gold camera icon in center
        icon_color = QColor("#6E0B17") if self.isEnabled() else QColor("#4A3535")
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(icon_color)
        body_w, body_h = 30.0, 21.0
        painter.drawRoundedRect(QRectF(cx - body_w / 2, cy - body_h / 2 + 2.5, body_w, body_h), 5.0, 5.0)
        painter.drawRoundedRect(QRectF(cx - 7.0, cy - body_h / 2 - 2.5, 14.0, 6.0), 2.5, 2.5)
        painter.setBrush(QColor("#FFF7DF"))
        painter.drawEllipse(QPointF(cx, cy + 2.5), 6.2, 6.2)
        painter.setBrush(icon_color)
        painter.drawEllipse(QPointF(cx, cy + 2.5), 3.4, 3.4)


class FramedLiveView(QWidget):
    """Tightly frames the camera Live View in a bright cream & champagne-gold rounded stage border."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._pixmap = QPixmap()
        self._flash_active = False
        self._disconnected = False
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def set_pixmap(self, pm: QPixmap) -> None:
        self._pixmap = pm
        self._disconnected = False
        self.update()

    def set_disconnected(self, disconnected: bool) -> None:
        self._disconnected = disconnected
        if disconnected:
            self._pixmap = QPixmap()
        self.update()

    def set_flash(self, active: bool) -> None:
        self._flash_active = active
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        pad = 16
        avail_w = max(120, self.width() - pad * 2)
        avail_h = max(90, self.height() - pad * 2)

        # Match the actual camera aspect ratio (or default 3:2 Canon DSLR aspect)
        if not self._pixmap.isNull() and self._pixmap.height() > 0:
            aspect = self._pixmap.width() / self._pixmap.height()
        else:
            aspect = 1.5

        if avail_w / avail_h > aspect:
            frame_h = avail_h
            frame_w = int(frame_h * aspect)
        else:
            frame_w = avail_w
            frame_h = int(frame_w / aspect)

        fx = (self.width() - frame_w) / 2.0
        fy = (self.height() - frame_h) / 2.0
        outer_rect = QRectF(fx - 10, fy - 10, frame_w + 20, frame_h + 20)
        inner_rect = QRectF(fx, fy, frame_w, frame_h)

        # Soft dark drop shadow behind the cream stage frame
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(35, 3, 7, 130))
        painter.drawRoundedRect(outer_rect.adjusted(4, 8, 4, 8), 24, 24)

        # Bright vintage cream frame with double champagne-gold border
        painter.setBrush(QColor("#FFF8E8") if self._flash_active else QColor("#F6E7C6"))
        painter.setPen(QPen(QColor("#E5B34B"), 4.0))
        painter.drawRoundedRect(outer_rect, 22, 22)

        # Clipped camera feed inside rounded inner_rect
        clip = QPainterPath()
        clip.addRoundedRect(inner_rect, 14, 14)
        painter.save()
        painter.setClipPath(clip)

        if not self._pixmap.isNull():
            painter.drawPixmap(inner_rect.toRect(), self._pixmap)
        else:
            grad = QLinearGradient(inner_rect.topLeft(), inner_rect.bottomRight())
            grad.setColorAt(0.0, QColor("#540914"))
            grad.setColorAt(1.0, QColor("#2F0409"))
            painter.fillRect(inner_rect, grad)
            # Subtle camera icon placeholder when waiting for Canon
            cx, cy = inner_rect.center().x(), inner_rect.center().y()
            painter.setBrush(QColor(246, 213, 130, 140))
            painter.drawRoundedRect(QRectF(cx - 34, cy - 22, 68, 46), 10, 10)
            painter.setBrush(QColor("#4A0710"))
            painter.drawEllipse(QPointF(cx, cy + 1), 14, 14)

        if self._flash_active:
            painter.fillRect(inner_rect, QColor(255, 248, 220, 195))

        painter.restore()
        # Crisp inner gold hairline
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor("#D49B35"), 2.0))
        painter.drawRoundedRect(inner_rect, 14, 14)
