"""Разделитель зон с тонкой линией и широкой областью захвата (страница «Проекты», панель изменений)."""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QSplitter, QSplitterHandle

from ..i18n import tr
from . import theme


class _PaneHandle(QSplitterHandle):
    """Ручка между зонами: тонкая линия, широкая область захвата, на наведении — цвет акцента."""

    def __init__(self, o, parent):
        super().__init__(o, parent)
        self.setAttribute(Qt.WA_Hover)
        self.setToolTip(tr("Потяните, чтобы изменить размер зон"))

    def paintEvent(self, _e):
        p = QPainter(self)
        hot = self.underMouse()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.ACCENT if hot else theme.BORDER))
        r = self.rect()
        w = 3 if hot else 1
        if self.orientation() == Qt.Horizontal:
            p.drawRoundedRect(QRectF(r.center().x() - w / 2, r.top() + 4, w, r.height() - 8), w / 2, w / 2)
        else:
            p.drawRoundedRect(QRectF(r.left(), r.center().y() - w / 2, r.width(), w), w / 2, w / 2)
        p.end()

    def enterEvent(self, e):
        super().enterEvent(e)
        self.update()

    def leaveEvent(self, e):
        super().leaveEvent(e)
        self.update()


class PaneSplitter(QSplitter):
    def __init__(self, o):
        super().__init__(o)
        self.setHandleWidth(11)
        self.setChildrenCollapsible(False)

    def createHandle(self):
        return _PaneHandle(self.orientation(), self)
