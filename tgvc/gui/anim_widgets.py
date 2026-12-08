"""Анимированные элементы: переключатель темы (слайдер) и кнопка с заливкой прогресса."""

from PySide6.QtCore import QEasingCurve, QRectF, QSize, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QTransform
from PySide6.QtWidgets import QAbstractButton, QToolButton

from . import theme
from .painting import icon


def _mix(a: QColor, b: QColor, t: float) -> QColor:
    return QColor(int(a.red() + (b.red() - a.red()) * t), int(a.green() + (b.green() - a.green()) * t),
                  int(a.blue() + (b.blue() - a.blue()) * t))


class ThemeSwitch(QAbstractButton):
    """Слайдер темы: ручка с солнцем слева (светлая) или с луной справа (тёмная).

    По нажатию switched приходит сразу (тема меняется без ожидания), а ручка доезжает до места
    уже в новом окне — animate_from().
    """

    switched = Signal()

    W, H = 56, 28

    def __init__(self, dark: bool, parent=None):
        super().__init__(parent)
        self.setFixedSize(self.W, self.H)
        self.setCursor(Qt.PointingHandCursor)
        self.setProperty("noRipple", True)
        self._dark = dark
        self._pos = 1.0 if dark else 0.0
        self._sun = icon("sun", "#f5a524", 16).pixmap(16, 16)
        self._moon = icon("moon", "#5b6cff", 16).pixmap(16, 16)
        self._sun_dim = icon("sun", theme.MUTED, 14).pixmap(14, 14)
        self._moon_dim = icon("moon", theme.MUTED, 14).pixmap(14, 14)
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(260)
        self._anim.setEasingCurve(QEasingCurve.InOutCubic)
        self._anim.valueChanged.connect(self._set_pos)
        self.clicked.connect(self._flip)

    def _set_pos(self, v):
        self._pos = float(v)
        self.update()

    def _flip(self):
        self._dark = not self._dark
        self._animate()
        self.switched.emit()

    def animate_from(self, dark: bool):
        """Показать переезд ручки из прежнего положения (после пересборки окна)."""
        self._pos = 1.0 if dark else 0.0
        self._animate()

    def _animate(self):
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if self._dark else 0.0)
        self._anim.start()

    def is_dark(self) -> bool:
        return self._dark

    def sizeHint(self):
        return QSize(self.W, self.H)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        t = self._pos
        r = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        # дорожка: светлая днём, тёмно-синяя ночью
        p.setPen(QColor(theme.BORDER_STRONG if not self.underMouse() else theme.BORDER_HOVER))
        p.setBrush(_mix(QColor("#dfe7f3"), QColor("#1b2238"), t))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        # подсказка второго режима на свободной стороне
        cy = self.height() / 2
        p.setOpacity(1 - abs(t - 0.5) * 0.6)
        if t < 0.5:
            p.drawPixmap(int(self.width() - 7 - 14), int(cy - 7), self._moon_dim)
        else:
            p.drawPixmap(7, int(cy - 7), self._sun_dim)
        p.setOpacity(1)
        # ручка
        d = self.height() - 6
        x = 3 + (self.width() - d - 6) * t
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 40))
        p.drawEllipse(QRectF(x, 4, d, d))
        p.setBrush(_mix(QColor("#ffffff"), QColor("#2c3555"), t))
        p.drawEllipse(QRectF(x, 3, d, d))
        # солнце поворачивается и превращается в луну
        pm = self._sun if t < 0.5 else self._moon
        p.save()
        p.translate(x + d / 2, 3 + d / 2)
        p.rotate(t * 180)
        p.setOpacity(abs(t - 0.5) * 2)
        p.drawPixmap(-8, -8, pm)
        p.restore()
        p.end()


class FillButton(QToolButton):
    """Кнопка, которая заливается слева направо, пока идёт операция (как «Fetching origin»).

    start() — начать (заливка растёт и замедляется, значок крутится), finish() — дозаполнить
    до конца и плавно погасить. Настоящего процента нет, поэтому рост — по кривой: быстро в начале,
    всё медленнее к 90 %.
    """

    def __init__(self, ic: str, parent=None):
        super().__init__(parent)
        self._icon_name = ic
        self._base = icon(ic, theme.TEXT, 18).pixmap(18, 18)
        self.setIcon(icon(ic, theme.TEXT, 18))
        self._fill = 0.0
        self._alpha = 0.0
        self._angle = 0.0
        self._busy = False
        self._tick = QTimer(self)
        self._tick.setInterval(16)
        self._tick.timeout.connect(self._step)
        self._fade = QVariantAnimation(self)
        self._fade.setDuration(320)
        self._fade.valueChanged.connect(self._set_alpha)
        self._fade.finished.connect(self._faded)

    def busy(self) -> bool:
        return self._busy

    def start(self):
        self._fade.stop()
        self._busy = True
        self._fill = 0.02
        self._alpha = 1.0
        self._tick.start()
        self.update()

    def finish(self):
        if not self._busy:
            return
        self._busy = False

    def _step(self):
        if self._busy:
            self._fill += (0.9 - self._fill) * 0.02       # асимптотически к 90 %
        else:
            self._fill = min(1.0, self._fill + 0.06)       # быстро дозаполнить
            if self._fill >= 1.0 and self._fade.state() != QVariantAnimation.Running and self._alpha > 0:
                self._fade.setStartValue(1.0)
                self._fade.setEndValue(0.0)
                self._fade.start()
        self._angle = (self._angle + 7) % 360 if self._busy or self._alpha > 0.5 else self._angle
        self._apply_icon()
        self.update()

    def _set_alpha(self, v):
        self._alpha = float(v)
        self.update()

    def _faded(self):
        self._tick.stop()
        self._fill = 0.0
        self._angle = 0.0
        self._apply_icon()
        self.update()

    def _apply_icon(self):
        if self._angle == 0:
            self.setIcon(icon(self._icon_name, theme.TEXT, 18))
            return
        pm = self._base.transformed(QTransform().rotate(self._angle), Qt.SmoothTransformation)
        side = self._base.width()
        dx, dy = (pm.width() - side) // 2, (pm.height() - side) // 2
        pm = pm.copy(dx, dy, side, side)
        pm.setDevicePixelRatio(self._base.devicePixelRatio())
        self.setIcon(pm)

    def paintEvent(self, e):
        super().paintEvent(e)
        if self._alpha <= 0 or self._fill <= 0:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        clip = QPainterPath()
        clip.addRoundedRect(r, 6, 6)
        p.setClipPath(clip)
        c = QColor(theme.ACCENT)
        c.setAlphaF(0.30 * self._alpha)
        p.fillRect(QRectF(r.x(), r.y(), r.width() * self._fill, r.height()), c)
        # яркая кромка заливки
        edge = QColor(theme.ACCENT)
        edge.setAlphaF(0.85 * self._alpha)
        p.fillRect(QRectF(r.x() + r.width() * self._fill - 2, r.y(), 2, r.height()), edge)
        p.end()
