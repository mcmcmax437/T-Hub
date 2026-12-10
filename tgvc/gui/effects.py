"""Отклик на нажатия: «волна» от точки клика по кнопкам и карточкам, затемнение при перетаскивании файлов,
слайдер темы и плавная смена оформления."""

import math

from PySide6.QtCore import QEasingCurve, QEvent, QObject, QPointF, QRectF, Qt, QVariantAnimation, Signal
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
            radius = h / 2 if obj.objectName() in ("iconTile", "themeToggle") else min(8.0, h / 2)
            ripple_on(obj, ev.position(), radius=radius)
        return False


class DropOverlay(QWidget):
    """Полупрозрачная подложка с рамкой и подсказкой над зоной, куда можно бросить файлы."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.title = ""
        self.subtitle = ""
        self.hide()

    def show_text(self, title: str, subtitle: str, rect=None):
        """rect — зона в координатах родителя (по умолчанию весь родитель)."""
        self.title, self.subtitle = title, subtitle
        self.setGeometry(rect if rect is not None else self.parentWidget().rect())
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
        r = QRectF(self.rect()).adjusted(10, 10, -10, -10)
        tint = QColor(theme.ACCENT)
        tint.setAlpha(22)
        p.setBrush(tint)
        p.setPen(QPen(QColor(theme.ACCENT), 2, Qt.DashLine))
        p.drawRoundedRect(r, 16, 16)
        c = r.center()
        if r.height() < 240:  # низкая зона (полоса карточек проектов): значок и текст в одну строку
            f = p.font()
            f.setPointSizeF(13)
            f.setBold(True)
            p.setFont(f)
            title_w = p.fontMetrics().horizontalAdvance(self.title)
            f2 = p.font()
            f2.setPointSizeF(10)
            f2.setBold(False)
            p.setFont(f2)
            sub_w = min(p.fontMetrics().horizontalAdvance(self.subtitle), int(r.width()) - 120)
            text_w = max(title_w, sub_w)
            x = c.x() - (40 + text_w) / 2
            p.drawPixmap(int(x), int(c.y() - 16), icon("upload", theme.ACCENT, 32).pixmap(32, 32))
            p.setFont(f)
            p.setPen(QColor(theme.STRONG))
            p.drawText(QRectF(x + 44, c.y() - 26, text_w + 4, 26), Qt.AlignLeft | Qt.AlignVCenter, self.title)
            p.setFont(f2)
            p.setPen(QColor(theme.MUTED))
            p.drawText(QRectF(x + 44, c.y(), sub_w + 4, 24), Qt.AlignLeft | Qt.AlignVCenter,
                       p.fontMetrics().elidedText(self.subtitle, Qt.ElideRight, sub_w))
            p.end()
            return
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


class ThemeSwitch(QWidget):
    """Слайдер темы: луна слева (тёмная), солнце справа (светлая), ручка плавно переезжает.

    Сигнал switched(light) приходит сразу при нажатии — смена темы начинается без ожидания.
    start — откуда ручка начинает ехать (0..1): окно пересоздаёт слайдер в новой теме,
    и новый слайдер доигрывает движение ручки одновременно с раскрытием темы.
    """

    switched = Signal(bool)
    W, H = 66, 32

    def __init__(self, light: bool, parent: QWidget | None = None, start: float | None = None):
        super().__init__(parent)
        self.setFixedSize(self.W, self.H)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName("theme")
        self._light = light
        self._pos = 1.0 if light else 0.0
        self._press = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(260)
        self._anim.setEasingCurve(QEasingCurve.InOutCubic)
        self._anim.valueChanged.connect(self._step)
        self._press_anim = QVariantAnimation(self)
        self._press_anim.setDuration(120)
        self._press_anim.valueChanged.connect(self._step_press)
        if start is not None and start != self._pos:
            self._slide(start)

    def _step(self, v):
        self._pos = float(v)
        self.update()

    def _step_press(self, v):
        self._press = float(v)
        self.update()

    def _pressed(self, down: bool):
        self._press_anim.stop()
        self._press_anim.setStartValue(self._press)
        self._press_anim.setEndValue(1.0 if down else 0.0)
        self._press_anim.start()

    def _slide(self, start: float):
        self._pos = start
        self._anim.stop()
        self._anim.setStartValue(start)
        self._anim.setEndValue(1.0 if self._light else 0.0)
        self._anim.start()

    def position(self) -> float:
        return self._pos

    def toggle(self):
        self._light = not self._light
        self._slide(self._pos)
        self.switched.emit(self._light)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._pressed(True)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._pressed(False)
            if self.rect().contains(e.position().toPoint()):
                self.toggle()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            self.toggle()
        else:
            super().keyPressEvent(e)

    def paintEvent(self, _e):
        from .painting import icon
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        h, w = self.H, self.W
        border = QColor(theme.ACCENT if self.hasFocus() else theme.BORDER_STRONG)
        p.setPen(QPen(border, 1))
        p.setBrush(QColor(theme.INPUT))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), h / 2, h / 2)
        # иконки на дорожке: под ручкой не видны, на свободной стороне — приглушённые
        isz = 16
        y = (h - isz) / 2
        left_x, right_x = (h - isz) / 2, w - h + (h - isz) / 2
        p.setOpacity(0.25 + 0.75 * self._pos)
        p.drawPixmap(QPointF(left_x, y), icon("moon", theme.MUTED, isz).pixmap(isz, isz))
        p.setOpacity(0.25 + 0.75 * (1 - self._pos))
        p.drawPixmap(QPointF(right_x, y), icon("sun", theme.MUTED, isz).pixmap(isz, isz))
        p.setOpacity(1.0)
        # ручка: вытягивается при нажатии, едет по дорожке, иконка в ней сменяется на середине пути
        d = h - 8
        kw = d + 8 * self._press
        x = 4 + (w - kw - 8) * self._pos
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.ACCENT))
        p.drawRoundedRect(QRectF(x, 4, kw, d), d / 2, d / 2)
        name = "sun" if self._pos >= 0.5 else "moon"
        fade = abs(self._pos - 0.5) * 2  # иконка гаснет к середине и проявляется снова
        p.setOpacity(0.35 + 0.65 * fade)
        ksz = 14
        p.drawPixmap(QPointF(x + (kw - ksz) / 2, 4 + (d - ksz) / 2), icon(name, "#ffffff", ksz).pixmap(ksz, ksz))
        p.end()


class ThemeReveal(QWidget):
    """Плавная смена оформления: снимок старого вида поверх нового.

    center задан — в снимке расходится круглое «окно» от этой точки (смена темы),
    иначе снимок просто тает (смена языка). Мышь не перехватывает, удаляет себя сам.
    """

    def __init__(self, parent: QWidget, snapshot, center: QPointF | None = None, ms: int = 520,
                 start: bool = True):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setGeometry(parent.rect())
        self.pm = snapshot
        self.center = center
        r = QRectF(self.rect())
        self.max_r = 0.0 if center is None else max(math.hypot(center.x() - x, center.y() - y)
                                                    for x in (r.left(), r.right()) for y in (r.top(), r.bottom()))
        self.t = 0.0
        self.anim = QVariantAnimation(self)
        self.anim.setStartValue(0.0)
        self.anim.setEndValue(1.0)
        self.anim.setDuration(ms if center is not None else 260)
        self.anim.setEasingCurve(QEasingCurve.InOutCubic if center is not None else QEasingCurve.OutCubic)
        self.anim.valueChanged.connect(self._step)
        self.anim.finished.connect(self.deleteLater)
        self.show()
        self.raise_()
        if start:
            self.anim.start()

    def begin(self):
        """Запустить анимацию (если создан с start=False — пока окно перестраивается под снимком)."""
        self.anim.start()

    def _step(self, v):
        self.t = float(v)
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self.center is None:
            p.setOpacity(1 - self.t)
        else:
            clip = QPainterPath()
            clip.addRect(QRectF(self.rect()))
            hole = QPainterPath()
            r = self.max_r * self.t
            hole.addEllipse(self.center, r, r)
            p.setClipPath(clip.subtracted(hole))
        p.drawPixmap(0, 0, self.pm)
        p.end()
