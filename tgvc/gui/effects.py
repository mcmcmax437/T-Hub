"""Отклик на нажатия: «волна» от точки клика по кнопкам и карточкам, затемнение при перетаскивании файлов."""

import math

from PySide6.QtCore import QEasingCurve, QEvent, QObject, QPointF, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QAbstractButton, QCheckBox, QRadioButton, QWidget

from . import theme

RIPPLE_MS = 520


class Ripple(QWidget):
    """Расходящийся круг поверх виджета. Не перехватывает мышь, удаляет себя по окончании."""

    def __init__(self, parent: QWidget, rect: QRectF, center: QPointF, radius: float, color: QColor):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setGeometry(rect.toAlignedRect())
        self.clip = QRectF(0, 0, rect.width(), rect.height())
        self.center = center - rect.topLeft()
        self.corner = radius
        self.color = QColor(color)
        self.max_r = max(math.hypot(self.center.x() - x, self.center.y() - y)
                         for x in (0, rect.width()) for y in (0, rect.height()))
        self.t = 0.0
        self.anim = QVariantAnimation(self)
        self.anim.setStartValue(0.0)
        self.anim.setEndValue(1.0)
        self.anim.setDuration(RIPPLE_MS)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.anim.valueChanged.connect(self._step)
        self.anim.finished.connect(self.deleteLater)
        self.show()
        self.raise_()
        self.anim.start()

    def _step(self, v):
        self.t = float(v)
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(self.clip, self.corner, self.corner)
        p.setClipPath(path)
        c = QColor(self.color)
        # заливка всей кнопки быстро вспыхивает и гаснет, круг расходится чуть дольше
        flash = QColor(c)
        flash.setAlphaF(c.alphaF() * 0.45 * max(0.0, 1 - self.t * 1.6))
        p.fillRect(self.clip, flash)
        c.setAlphaF(c.alphaF() * (1 - self.t))
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        r = self.max_r * (0.15 + 0.85 * self.t)
        p.drawEllipse(self.center, r, r)
        p.end()


def ripple_color(widget: QWidget) -> QColor:
    """Белая волна на цветных кнопках, иначе — цвет текста темы."""
    solid = widget.objectName() in ("accent", "danger")
    c = QColor("#ffffff" if solid else theme.TEXT)
    c.setAlphaF(0.32 if solid else (0.18 if theme.current == "dark" else 0.14))
    return c


def ripple_on(widget: QWidget, pos: QPointF, rect: QRectF | None = None, radius: float = 6.0) -> None:
    rect = rect or QRectF(widget.rect())
    Ripple(widget, rect, pos, radius, ripple_color(widget))


class PressEffects(QObject):
    """Фильтр приложения: волна на любой кнопке при нажатии левой кнопкой мыши."""

    def eventFilter(self, obj, ev):
        if (ev.type() == QEvent.MouseButtonPress and isinstance(obj, QAbstractButton)
                and not isinstance(obj, (QCheckBox, QRadioButton)) and ev.button() == Qt.LeftButton
                and obj.isEnabled() and not obj.property("noRipple")):
            h = obj.height()
            radius = h / 2 if obj.objectName() == "iconTile" else min(8.0, h / 2)
            ripple_on(obj, ev.position(), radius=radius)
        return False


class DropOverlay(QWidget):
    """Полупрозрачная подложка с рамкой и подсказкой, пока над окном перетаскивают файлы."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.title = ""
        self.subtitle = ""
        self.hide()

    def show_text(self, title: str, subtitle: str):
        self.title, self.subtitle = title, subtitle
        self.setGeometry(self.parentWidget().rect())
        self.raise_()
        self.show()
        self.update()

    def paintEvent(self, _e):
        from .painting import icon
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        bg = QColor(theme.BG)
        bg.setAlpha(225)
        p.fillRect(self.rect(), bg)
        r = QRectF(self.rect()).adjusted(18, 18, -18, -18)
        tint = QColor(theme.ACCENT)
        tint.setAlpha(22)
        p.setBrush(tint)
        p.setPen(QPen(QColor(theme.ACCENT), 2, Qt.DashLine))
        p.drawRoundedRect(r, 16, 16)
        c = r.center()
        p.drawPixmap(int(c.x() - 28), int(c.y() - 78), icon("upload", theme.ACCENT, 56).pixmap(56, 56))
        f = p.font()
        f.setPointSizeF(16)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(theme.STRONG))
        p.drawText(QRectF(r.x(), c.y() - 8, r.width(), 34), Qt.AlignCenter, self.title)
        f.setPointSizeF(10.5)
        f.setBold(False)
        p.setFont(f)
        p.setPen(QColor(theme.MUTED))
        p.drawText(QRectF(r.x() + 40, c.y() + 30, r.width() - 80, 48), Qt.AlignHCenter | Qt.TextWordWrap,
                   self.subtitle)
        p.end()
