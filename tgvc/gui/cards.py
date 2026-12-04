"""Карточки проектов, папок и файлов.

Карточки не являются отдельными виджетами: их рисует делегат внутри QListView.
Поэтому даже папка с тысячами файлов открывается и прокручивается мгновенно.
Миниатюры картинок читаются в пуле потоков и кешируются.
"""

import math
from pathlib import Path

from PySide6.QtCore import (QAbstractListModel, QEvent, QModelIndex, QObject, QPoint, QRect, QRectF,
                            QRunnable, QSize, Qt, QThreadPool, Signal)
from PySide6.QtGui import QColor, QFont, QFontMetrics, QImage, QImageReader, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QAbstractItemView, QListView, QStyle, QStyledItemDelegate

from ..i18n import tr
from . import theme
from .painting import icon, kind_of, paint_file_icon, paint_folder

ROLE = Qt.UserRole + 1

SIZES = {  # размеры карточек в режиме сетки
    "project": QSize(232, 142),
    "folder": QSize(244, 136),
    "file": QSize(244, 198),
}
LIST_ROW = 46


# ---- миниатюры ------------------------------------------------------------------------

class _ThumbSignals(QObject):
    ready = Signal(str, QImage)


class _ThumbJob(QRunnable):
    def __init__(self, path: str, signals: _ThumbSignals):
        super().__init__()
        self.path, self.signals = path, signals

    def run(self):
        reader = QImageReader(self.path)
        reader.setAutoTransform(True)
        s = reader.size()
        if s.isValid() and s.width() > 0:
            k = max(480 / s.width(), 260 / s.height())
            if k < 1:
                reader.setScaledSize(QSize(max(1, int(s.width() * k)), max(1, int(s.height() * k))))
        img = reader.read()
        self.signals.ready.emit(self.path, img if not img.isNull() else QImage())


class Thumbnails(QObject):
    updated = Signal(str)

    def __init__(self):
        super().__init__()
        self.cache: dict[str, QPixmap | None] = {}
        self._pending: dict[str, str] = {}
        self.pool = QThreadPool()
        self.pool.setMaxThreadCount(4)
        self.signals = _ThumbSignals()
        self.signals.ready.connect(self._ready)

    def get(self, path: str, key: str) -> QPixmap | None:
        if key in self.cache:
            return self.cache[key]
        self.cache[key] = None  # загрузка уже запрошена
        self._pending[path] = key
        self.pool.start(_ThumbJob(path, self.signals))
        return None

    def _ready(self, path: str, img: QImage):
        key = self._pending.pop(path, None)
        if key is not None and not img.isNull():
            self.cache[key] = QPixmap.fromImage(img)
            self.updated.emit(key)


THUMBS: Thumbnails | None = None


def thumbs() -> Thumbnails:
    global THUMBS
    if THUMBS is None:
        THUMBS = Thumbnails()
    return THUMBS


# ---- модель -----------------------------------------------------------------------------

class CardModel(QAbstractListModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.items: list[dict] = []

    def set_items(self, items: list[dict]):
        self.beginResetModel()
        self.items = items
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.items)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        it = self.items[index.row()]
        if role == ROLE:
            return it
        if role == Qt.DisplayRole:
            return it.get("title", "")
        if role == Qt.ToolTipRole:
            return it.get("tooltip")
        return None

    def refresh_key(self, key: str):
        for i, it in enumerate(self.items):
            if it.get("thumb_key") == key:
                idx = self.index(i)
                self.dataChanged.emit(idx, idx)


# ---- делегат -----------------------------------------------------------------------------

def _elide(text: str, font: QFont, width: int) -> str:
    return QFontMetrics(font).elidedText(text, Qt.ElideMiddle, int(width))


class CardDelegate(QStyledItemDelegate):
    menu_requested = Signal(QModelIndex, QPoint)
    add_clicked = Signal()

    def __init__(self, view: QListView):
        super().__init__(view)
        self.view = view
        self.list_mode = False
        self.f_title = QFont()
        self.f_title.setPointSizeF(10.5)
        self.f_title.setWeight(QFont.DemiBold)
        self.f_sub = QFont()
        self.f_sub.setPointSizeF(9.5)
        self.f_badge = QFont()
        self.f_badge.setPointSizeF(8)
        self.f_badge.setBold(True)
        self.more_icon = icon("more", theme.MUTED, 18).pixmap(18, 18)
        self.plus_icon = icon("plus", theme.TEXT, 28).pixmap(28, 28)
        self.cloud_icon = icon("cloud", theme.TEXT, 16).pixmap(16, 16)

    # геометрия
    def card_rect(self, option_rect: QRect) -> QRect:
        return option_rect.adjusted(6, 6, -6, -6) if not self.list_mode else option_rect.adjusted(2, 2, -2, -2)

    def more_rect(self, option_rect: QRect) -> QRect:
        r = self.card_rect(option_rect)
        if self.list_mode:
            return QRect(r.right() - 34, r.center().y() - 12, 26, 24)
        return QRect(r.right() - 36, r.top() + 8, 28, 22)

    def sizeHint(self, option, index):
        it = index.data(ROLE)
        if self.list_mode:
            return QSize(max(400, self.view.viewport().width() - 4), LIST_ROW)
        return SIZES["project" if it["kind"] in ("project", "cloud") else
                     "file" if it["kind"] in ("file", "add") else "folder"]

    def editorEvent(self, event, model, option, index):
        if event.type() == QEvent.MouseButtonRelease and event.button() == Qt.LeftButton:
            it = index.data(ROLE)
            if it["kind"] == "add":
                self.add_clicked.emit()
                return True
            if self.more_rect(option.rect).contains(event.position().toPoint()):
                self.menu_requested.emit(index, self.view.viewport().mapToGlobal(event.position().toPoint()))
                return True
        return super().editorEvent(event, model, option, index)

    # отрисовка
    def paint(self, p: QPainter, option, index):
        it = index.data(ROLE)
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        r = QRectF(self.card_rect(option.rect))
        hover = bool(option.state & QStyle.State_MouseOver)
        selected = bool(option.state & QStyle.State_Selected)

        if it["kind"] == "add":
            self._paint_add(p, r, hover)
            p.restore()
            return

        p.setPen(QPen(QColor(theme.ACCENT), 2) if selected and it.get("accent_select")
                 else QPen(QColor(theme.BORDER_STRONG if selected else theme.BORDER), 1))
        p.setBrush(QColor(theme.CARD_HOVER if hover or selected else theme.CARD))
        p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), 10 if self.list_mode else 12,
                          10 if self.list_mode else 12)

        if self.list_mode:
            self._paint_row(p, r, it)
        elif it["kind"] == "file":
            self._paint_file_card(p, r, it)
        else:
            self._paint_folder_card(p, r, it)
        if it["kind"] != "add" and (hover or selected or not self.list_mode):
            mr = self.more_rect(option.rect)
            p.drawPixmap(mr.center().x() - 9, mr.center().y() - 9, self.more_icon)
        p.restore()

    def _paint_add(self, p, r, hover):
        pen = QPen(QColor(theme.BORDER_STRONG if not hover else theme.ACCENT), 1.4, Qt.DashLine)
        p.setPen(pen)
        p.setBrush(QColor(255, 255, 255, 6 if hover else 0))
        p.drawRoundedRect(r.adjusted(1, 1, -1, -1), 12, 12)
        if self.list_mode:
            p.drawPixmap(int(r.x() + 14), int(r.center().y() - 14), self.plus_icon)
            p.setPen(QColor(theme.TEXT))
            p.setFont(self.f_title)
            p.drawText(r.adjusted(54, 0, 0, 0), Qt.AlignVCenter, tr("Загрузить файлы"))
            return
        p.drawPixmap(int(r.center().x() - 14), int(r.center().y() - 30), self.plus_icon)
        p.setPen(QColor(theme.TEXT))
        p.setFont(self.f_title)
        p.drawText(QRectF(r.x(), r.center().y() + 8, r.width(), 24), Qt.AlignCenter, tr("Загрузить файлы"))

    def _paint_folder_card(self, p, r, it):
        paint_folder(p, QRectF(r.x() + 18, r.y() + 20, 48, 40), it.get("color", theme.FOLDER_COLORS[0]))
        if it["kind"] == "cloud":
            badge = QRectF(r.x() + 52, r.y() + 46, 22, 22)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(theme.SELECTED))
            p.drawEllipse(badge)
            p.drawPixmap(int(badge.x() + 3), int(badge.y() + 3), self.cloud_icon)
        if it.get("favorite"):
            p.setPen(QColor(theme.STAR))
            p.setFont(self.f_title)
            p.drawText(QRectF(r.right() - 64, r.y() + 8, 24, 22), Qt.AlignCenter, "★")
        tw = r.width() - 36
        p.setPen(QColor(theme.TEXT))
        p.setFont(self.f_title)
        p.drawText(QRectF(r.x() + 18, r.y() + 72, tw, 22), Qt.AlignVCenter, _elide(it["title"], self.f_title, tw))
        p.setPen(QColor(theme.MUTED))
        p.setFont(self.f_sub)
        p.drawText(QRectF(r.x() + 18, r.y() + 96, tw, 20), Qt.AlignVCenter,
                   _elide(it.get("subtitle", ""), self.f_sub, tw))

    def _preview(self, p, area: QRectF, it, radius: float, top_only: bool):
        path = QPainterPath()
        if top_only:
            path.moveTo(area.left(), area.bottom())
            path.lineTo(area.left(), area.top() + radius)
            path.quadTo(area.left(), area.top(), area.left() + radius, area.top())
            path.lineTo(area.right() - radius, area.top())
            path.quadTo(area.right(), area.top(), area.right(), area.top() + radius)
            path.lineTo(area.right(), area.bottom())
            path.closeSubpath()
        else:
            path.addRoundedRect(area, radius, radius)
        p.save()
        p.setClipPath(path)
        k = kind_of(it["title"])
        pm = None
        if k == "image" and it.get("abs_path"):
            pm = thumbs().get(it["abs_path"], it["thumb_key"])
        if pm is not None and not pm.isNull():
            s = max(area.width() / pm.width(), area.height() / pm.height())
            w, h = pm.width() * s, pm.height() * s
            p.drawPixmap(QRectF(area.center().x() - w / 2, area.center().y() - h / 2, w, h), pm, QRectF(pm.rect()))
        elif k == "video":
            paint_file_icon(p, area, it["title"])
        else:
            p.fillRect(area, QColor(theme.PREVIEW))
            paint_file_icon(p, area.adjusted(0, 6, 0, -6), it["title"])
        p.restore()

    def _badge(self, p, x, y, text, color):
        p.setFont(self.f_badge)
        w = QFontMetrics(self.f_badge).horizontalAdvance(text) + 14
        rr = QRectF(x, y, w, 18)
        p.setPen(Qt.NoPen)
        c = QColor(color)
        c.setAlpha(230)
        p.setBrush(c)
        p.drawRoundedRect(rr, 9, 9)
        p.setPen(QColor("white"))
        p.drawText(rr, Qt.AlignCenter, text)

    def _paint_file_card(self, p, r, it):
        area = QRectF(r.x() + 1, r.y() + 1, r.width() - 2, 124)
        self._preview(p, area, it, 11, True)
        if it.get("status") == "A":
            self._badge(p, r.x() + 10, r.y() + 10, tr("новый"), theme.GREEN)
        elif it.get("status") == "M":
            self._badge(p, r.x() + 10, r.y() + 10, tr("изменён"), theme.YELLOW)
        tw = r.width() - 28
        p.setPen(QColor(theme.TEXT))
        p.setFont(self.f_title)
        p.drawText(QRectF(r.x() + 14, r.y() + 132, tw, 22), Qt.AlignVCenter, _elide(it.get("label", it["title"]), self.f_title, tw))
        p.setPen(QColor(theme.MUTED))
        p.setFont(self.f_sub)
        p.drawText(QRectF(r.x() + 14, r.y() + 156, tw, 20), Qt.AlignVCenter, it.get("subtitle", ""))

    def _paint_row(self, p, r, it):
        ic = QRectF(r.x() + 12, r.center().y() - 15, 30, 30)
        if it["kind"] == "file":
            self._preview(p, ic, it, 6, False)
        else:
            paint_folder(p, ic.adjusted(0, 3, 0, -3), it.get("color", theme.FOLDER_COLORS[0]))
        x = r.x() + 54
        right_w = 300
        tw = r.width() - (x - r.x()) - right_w - 44
        p.setPen(QColor(theme.TEXT))
        p.setFont(self.f_title)
        p.drawText(QRectF(x, r.y(), tw, r.height()), Qt.AlignVCenter, _elide(it.get("label", it["title"]), self.f_title, tw))
        p.setPen(QColor(theme.MUTED))
        p.setFont(self.f_sub)
        p.drawText(QRectF(r.right() - right_w - 40, r.y(), right_w, r.height()), Qt.AlignVCenter | Qt.AlignRight,
                   it.get("subtitle", ""))
        if it.get("status") in ("A", "M"):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(theme.GREEN if it["status"] == "A" else theme.YELLOW))
            p.drawEllipse(QRectF(x - 10, r.center().y() - 3, 6, 6))


# ---- представление -----------------------------------------------------------------------

class CardView(QListView):
    """Сетка карточек. auto_height=True — высота по содержимому (прокрутку даёт внешний контейнер)."""

    def __init__(self, auto_height: bool = True, horizontal: bool = False, parent=None):
        super().__init__(parent)
        self.auto_height = auto_height
        self.model_ = CardModel(self)
        self.setModel(self.model_)
        self.delegate = CardDelegate(self)
        self.setItemDelegate(self.delegate)
        self.setViewMode(QListView.IconMode)
        self.setMovement(QListView.Static)
        self.setResizeMode(QListView.Adjust)
        self.setUniformItemSizes(True)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setMouseTracking(True)
        self.setFrameShape(QListView.NoFrame)
        self.setSpacing(0)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.viewport().setAttribute(Qt.WA_Hover)
        if horizontal:
            self.setFlow(QListView.LeftToRight)
            self.setWrapping(False)
            self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        else:
            self.setWrapping(True)
        if auto_height:
            self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        thumbs().updated.connect(self.model_.refresh_key)

    def mousePressEvent(self, e):
        # волна от точки нажатия по карточке (клик, двойной клик и меню работают как прежде)
        idx = self.indexAt(e.position().toPoint())
        if idx.isValid() and e.button() in (Qt.LeftButton, Qt.RightButton):
            from .effects import ripple_on
            rect = QRectF(self.delegate.card_rect(self.visualRect(idx)))
            ripple_on(self.viewport(), e.position(), rect, 10 if self.delegate.list_mode else 12)
        super().mousePressEvent(e)

    def set_list_mode(self, on: bool):
        self.delegate.list_mode = on
        self.setViewMode(QListView.ListMode if on else QListView.IconMode)
        self.setWrapping(not on)
        self.setSpacing(2 if on else 0)
        self._fit()

    def set_items(self, items: list[dict]):
        self.model_.set_items(items)
        self._fit()

    def item_at(self, index) -> dict:
        return index.data(ROLE)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit()

    def _fit(self):
        if not self.auto_height:
            return
        n = self.model_.rowCount()
        if n == 0:
            self.setFixedHeight(0)
            return
        if self.delegate.list_mode:
            h = n * (LIST_ROW + 4) + 6
        else:
            cell = self.delegate.sizeHint(None, self.model_.index(0))
            per_row = max(1, self.viewport().width() // cell.width())
            h = math.ceil(n / per_row) * cell.height() + 6
        self.setFixedHeight(h)
