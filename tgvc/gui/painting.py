"""Векторная отрисовка: папки, значки типов файлов, иконки кнопок.

Всё рисуется кодом (QPainter), без внешних картинок — чётко на любом
масштабе экрана и не требует ресурсов в сборке.
"""

import math
import os

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath,
                           QPen, QPixmap)

from . import theme

IMAGE_EXT = {"png", "jpg", "jpeg", "gif", "bmp", "webp", "ico", "tif", "tiff", "svg"}
VIDEO_EXT = {"mp4", "mov", "avi", "mkv", "webm", "wmv", "m4v", "flv"}
AUDIO_EXT = {"mp3", "wav", "flac", "ogg", "m4a", "aac", "wma"}
ARCHIVE_EXT = {"zip", "rar", "7z", "tar", "gz", "bz2", "xz", "iso"}
CODE_EXT = {"py", "js", "ts", "tsx", "jsx", "rs", "c", "cpp", "h", "hpp", "cs", "java", "kt", "go",
            "php", "rb", "swift", "html", "css", "scss", "json", "xml", "yml", "yaml", "toml", "sql",
            "sh", "ps1", "bat", "md", "lua", "dart", "vue"}
DOC_COLORS = {
    "pdf": "#e5484d", "doc": "#2f6fdb", "docx": "#2f6fdb", "xls": "#1f9d55", "xlsx": "#1f9d55",
    "csv": "#1f9d55", "ppt": "#e8692b", "pptx": "#e8692b", "txt": "#8a93a3", "fig": "#a259ff",
    "psd": "#31a8ff", "ai": "#ff9a00", "exe": "#6b7280", "dll": "#6b7280",
}


def ext_of(name: str) -> str:
    return os.path.splitext(name)[1][1:].lower()


def kind_of(name: str) -> str:
    e = ext_of(name)
    if e in IMAGE_EXT:
        return "image"
    if e in VIDEO_EXT:
        return "video"
    if e in AUDIO_EXT:
        return "audio"
    if e in ARCHIVE_EXT:
        return "archive"
    if e in CODE_EXT:
        return "code"
    return "doc"


def type_color(name: str) -> str:
    e = ext_of(name)
    if e in DOC_COLORS:
        return DOC_COLORS[e]
    return {"video": "#7a7f8a", "audio": "#c2410c", "archive": "#d29922", "code": "#3b82f6",
            "image": "#14b8a6"}.get(kind_of(name), "#8a93a3")


# ---- папка ----------------------------------------------------------------------------

def paint_folder(p: QPainter, r: QRectF, color: str, emblem: str | None = None) -> None:
    """Папка в стиле macOS: задняя часть с ушком + передняя панель с градиентом.
    emblem — значок на передней панели: «icon:<имя>» (рисованный) или «emoji:<символ>»."""
    c = QColor(color)
    w, h = r.width(), r.height()
    x, y = r.x(), r.y()
    rad = h * 0.12
    back = QPainterPath()
    back.moveTo(x + rad, y)
    back.lineTo(x + w * 0.38, y)
    back.lineTo(x + w * 0.46, y + h * 0.13)
    back.lineTo(x + w - rad, y + h * 0.13)
    back.quadTo(x + w, y + h * 0.13, x + w, y + h * 0.13 + rad)
    back.lineTo(x + w, y + h - rad)
    back.quadTo(x + w, y + h, x + w - rad, y + h)
    back.lineTo(x + rad, y + h)
    back.quadTo(x, y + h, x, y + h - rad)
    back.lineTo(x, y + rad)
    back.quadTo(x, y, x + rad, y)
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(c.darker(125))
    p.drawPath(back)
    front = QRectF(x, y + h * 0.26, w, h * 0.74)
    g = QLinearGradient(front.topLeft(), front.bottomLeft())
    g.setColorAt(0, c.lighter(118))
    g.setColorAt(1, c)
    p.setBrush(QBrush(g))
    p.drawRoundedRect(front, rad, rad)
    p.restore()
    if emblem:
        paint_emblem(p, front, c, emblem)


# ---- значки на папках ---------------------------------------------------------------

# рисованные значки, которые можно поставить на папку (имена из icon())
EMBLEM_ICONS = ("star", "check", "warn", "lock", "key", "shield", "cloud", "database", "chart", "book",
                "globe", "palette", "gear", "github", "send", "phone", "sun", "moon", "history", "info")
# готовые эмодзи; можно вписать и любой свой
EMBLEM_EMOJI = ("🎮", "🎨", "🎵", "📷", "🎬", "💼", "📚", "📝", "💻", "🚀", "❤️", "🔥", "⭐", "📦",
                "🏠", "🧪", "💰", "🔒", "✅", "⚠️", "🌍", "🎓", "🛒", "🐱")
_EMBLEM_CACHE: dict = {}


def emblem_font(px: float) -> QFont:
    f = QFont("Segoe UI Emoji")
    f.setPixelSize(max(1, int(round(px))))
    return f


def paint_emblem(p: QPainter, front: QRectF, folder: QColor, emblem: str) -> None:
    """Значок по центру передней панели папки: рисованный — «выдавлен» тоном папки, эмодзи — в цвете."""
    kind, _, value = emblem.partition(":")
    if not value:
        return
    size = min(front.width(), front.height()) * 0.62
    box = QRectF(front.center().x() - size / 2, front.center().y() - size / 2, size, size)
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    if kind == "emoji":
        p.setFont(emblem_font(size * 0.86))
        p.setPen(QColor("#000000"))
        p.drawText(box.adjusted(-size, -size * 0.2, size, size * 0.2), Qt.AlignCenter, value)
    elif kind == "icon":
        # резкость при любом масштабе: пиксмап в разрешении устройства, линии той же толщины
        dev = p.transform().m11() * (p.device().devicePixelRatioF() if p.device() else 1)
        ratio = max(2.0, math.ceil(dev * 2) / 2)
        logical = max(8, int(round(size)))
        dark = QColor(folder).darker(175)
        dark.setAlpha(225)
        light = QColor(255, 255, 255, 70)
        for col, dy in ((light, 0.8), (dark, 0.0)):  # светлая тень снизу — эффект тиснения
            key = (value, col.name(QColor.HexArgb), logical, ratio)
            pm = _EMBLEM_CACHE.get(key)
            if pm is None:
                if len(_EMBLEM_CACHE) > 400:
                    _EMBLEM_CACHE.clear()
                pm = icon(value, col.name(QColor.HexArgb), logical, ratio=ratio,
                          width=max(1.8, logical / 11), raw=True)
                _EMBLEM_CACHE[key] = pm
            p.drawPixmap(box.translated(0, dy * size / 18), pm, QRectF(pm.rect()))
    p.restore()


def emblem_glyph(emblem: str, size: int = 22) -> QPixmap:
    """Сам значок без папки — для выбора значка в меню."""
    kind, _, value = emblem.partition(":")
    if kind == "icon":
        return icon(value, theme.TEXT, size, width=1.8, raw=True)
    pm = QPixmap(size * 2, size * 2)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setFont(emblem_font(size * 0.82))
    q.drawText(QRectF(-size, 0, size * 3, size), Qt.AlignCenter, value)
    q.end()
    return pm


def emblem_preview(emblem: str | None, color: str, size: int = 28) -> QPixmap:
    """Маленькая папка со значком — для меню и выбора значка."""
    pm = QPixmap(size * 2, size * 2)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    paint_folder(q, QRectF(1, size * 0.1, size - 2, size * 0.82), color, emblem)
    q.end()
    return pm


# ---- значки файлов ------------------------------------------------------------------

def paint_file_icon(p: QPainter, r: QRectF, name: str) -> None:
    """Значок документа: лист с загнутым углом и цветной плашкой расширения."""
    e = ext_of(name).upper()[:4] or "FILE"
    color = QColor(type_color(name))
    k = kind_of(name)
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    if k == "video":
        _paint_video(p, r)
        p.restore()
        return
    size = min(r.width(), r.height())
    w, h = size * 0.62, size * 0.78
    x, y = r.center().x() - w / 2, r.center().y() - h / 2
    fold = w * 0.3
    sheet = QPainterPath()
    sheet.moveTo(x + 6, y)
    sheet.lineTo(x + w - fold, y)
    sheet.lineTo(x + w, y + fold)
    sheet.lineTo(x + w, y + h - 6)
    sheet.quadTo(x + w, y + h, x + w - 6, y + h)
    sheet.lineTo(x + 6, y + h)
    sheet.quadTo(x, y + h, x, y + h - 6)
    sheet.lineTo(x, y + 6)
    sheet.quadTo(x, y, x + 6, y)
    p.setPen(Qt.NoPen)
    p.setBrush(color if e == "PDF" else QColor(theme.FILE_SHEET))
    p.drawPath(sheet)
    corner = QPainterPath()
    corner.moveTo(x + w - fold, y)
    corner.lineTo(x + w - fold, y + fold - 4)
    corner.quadTo(x + w - fold, y + fold, x + w - fold + 4, y + fold)
    corner.lineTo(x + w, y + fold)
    corner.closeSubpath()
    p.setBrush(QColor(255, 255, 255, 70) if e == "PDF" else QColor(theme.FILE_FOLD))
    p.drawPath(corner)
    f = QFont()
    f.setBold(True)
    f.setPixelSize(max(9, int(size * (0.15 if len(e) <= 3 else 0.12))))
    p.setFont(f)
    if e == "PDF":
        p.setPen(QColor("white"))
        p.drawText(QRectF(x, y + h * 0.35, w, h * 0.4), Qt.AlignCenter, "PDF")
    else:
        badge = QRectF(x - w * 0.12, y + h * 0.52, w * 0.85, h * 0.26)
        p.setBrush(color)
        p.drawRoundedRect(badge, 4, 4)
        p.setPen(QColor("white"))
        p.drawText(badge, Qt.AlignCenter, e)
        p.setPen(QPen(QColor(theme.FILE_LINES), max(1.5, size * 0.025), Qt.SolidLine, Qt.RoundCap))
        for i in range(3):
            yy = y + h * (0.2 + i * 0.1)
            p.drawLine(QPointF(x + w * 0.18, yy), QPointF(x + w * (0.7 if i < 2 else 0.5), yy))
    p.restore()


def _paint_video(p: QPainter, r: QRectF) -> None:
    g = QLinearGradient(r.topLeft(), r.bottomRight())
    g.setColorAt(0, QColor("#26282c"))
    g.setColorAt(1, QColor("#3d4047"))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(g))
    p.drawRect(r)
    c = r.center()
    s = min(r.width(), r.height()) * 0.16
    tri = QPainterPath()
    tri.moveTo(c.x() - s * 0.7, c.y() - s)
    tri.lineTo(c.x() + s, c.y())
    tri.lineTo(c.x() - s * 0.7, c.y() + s)
    tri.closeSubpath()
    p.setBrush(QColor(255, 255, 255, 230))
    p.drawPath(tri)


# ---- иконки кнопок ------------------------------------------------------------------

def icon(name: str, color: str | None = None, size: int = 18, ratio: float = 2, width: float = 1.7,
         raw: bool = False):
    """Простые линейные иконки для кнопок интерфейса."""
    color = color or theme.TEXT
    pm = QPixmap(int(size * ratio), int(size * ratio))
    pm.setDevicePixelRatio(ratio)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    pen = QPen(QColor(color), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    s = size
    m = s * 0.15

    def line(x1, y1, x2, y2):
        p.drawLine(QPointF(x1 * s, y1 * s), QPointF(x2 * s, y2 * s))

    if name == "folder":
        path = QPainterPath()
        path.moveTo(m, s * 0.28)
        path.lineTo(s * 0.4, s * 0.28)
        path.lineTo(s * 0.48, s * 0.36)
        path.lineTo(s - m, s * 0.36)
        path.lineTo(s - m, s * 0.8)
        path.lineTo(m, s * 0.8)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "star":
        pts = []
        for i in range(10):
            a = -math.pi / 2 + i * math.pi / 5
            rr = s * (0.4 if i % 2 == 0 else 0.17)
            pts.append(QPointF(s / 2 + rr * math.cos(a), s * 0.53 + rr * math.sin(a)))
        path = QPainterPath(pts[0])
        for pt in pts[1:]:
            path.lineTo(pt)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "gear":
        c = QPointF(s / 2, s / 2)
        p.drawEllipse(c, s * 0.12, s * 0.12)
        path = QPainterPath()
        for i in range(16):
            a = i * math.pi / 8
            rr = s * (0.38 if i % 2 == 0 else 0.29)
            pt = QPointF(s / 2 + rr * math.cos(a), s / 2 + rr * math.sin(a))
            path.moveTo(pt) if i == 0 else path.lineTo(pt)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "grid":
        for gx in (0.2, 0.56):
            for gy in (0.2, 0.56):
                p.drawRoundedRect(QRectF(gx * s, gy * s, s * 0.25, s * 0.25), 2, 2)
    elif name == "list":
        for yy in (0.28, 0.5, 0.72):
            line(0.2, yy, 0.8, yy)
    elif name in ("layout_top", "layout_side"):  # окно из двух зон: проекты сверху / слева
        p.drawRoundedRect(QRectF(0.16 * s, 0.2 * s, 0.68 * s, 0.6 * s), 2, 2)
        if name == "layout_top":
            line(0.16, 0.4, 0.84, 0.4)
        else:
            line(0.38, 0.2, 0.38, 0.8)
    elif name == "plus":
        line(0.5, 0.2, 0.5, 0.8)
        line(0.2, 0.5, 0.8, 0.5)
    elif name == "pause":
        line(0.38, 0.25, 0.38, 0.75)
        line(0.62, 0.25, 0.62, 0.75)
    elif name == "play":
        path = QPainterPath()
        path.moveTo(s * 0.34, s * 0.24)
        path.lineTo(s * 0.76, s * 0.5)
        path.lineTo(s * 0.34, s * 0.76)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "close":
        line(0.28, 0.28, 0.72, 0.72)
        line(0.72, 0.28, 0.28, 0.72)
    elif name == "upload":
        path = QPainterPath()
        path.moveTo(s * 0.3, s * 0.72)
        path.cubicTo(s * 0.05, s * 0.72, s * 0.05, s * 0.4, s * 0.3, s * 0.42)
        path.cubicTo(s * 0.32, s * 0.18, s * 0.68, s * 0.18, s * 0.7, s * 0.4)
        path.cubicTo(s * 0.95, s * 0.4, s * 0.95, s * 0.72, s * 0.7, s * 0.72)
        p.drawPath(path)
        line(0.5, 0.82, 0.5, 0.5)
        line(0.4, 0.6, 0.5, 0.5)
        line(0.6, 0.6, 0.5, 0.5)
    elif name == "download":
        line(0.5, 0.18, 0.5, 0.64)
        line(0.32, 0.47, 0.5, 0.65)
        line(0.68, 0.47, 0.5, 0.65)
        line(0.2, 0.82, 0.8, 0.82)
    elif name == "search":
        p.drawEllipse(QPointF(s * 0.44, s * 0.44), s * 0.24, s * 0.24)
        line(0.62, 0.62, 0.82, 0.82)
    elif name == "zoom":  # размер значков: маленький и большой квадраты
        p.drawRoundedRect(QRectF(s * 0.14, s * 0.52, s * 0.3, s * 0.3), s * 0.05, s * 0.05)
        p.drawRoundedRect(QRectF(s * 0.5, s * 0.16, s * 0.36, s * 0.66), s * 0.06, s * 0.06)
    elif name == "back":
        line(0.6, 0.25, 0.37, 0.5)
        line(0.37, 0.5, 0.6, 0.75)
    elif name == "forward":
        line(0.4, 0.25, 0.63, 0.5)
        line(0.63, 0.5, 0.4, 0.75)
    elif name == "up":
        line(0.5, 0.78, 0.5, 0.24)
        line(0.28, 0.45, 0.5, 0.23)
        line(0.72, 0.45, 0.5, 0.23)
    elif name == "filter":
        path = QPainterPath()
        path.moveTo(s * 0.16, s * 0.24)
        path.lineTo(s * 0.84, s * 0.24)
        path.lineTo(s * 0.58, s * 0.54)
        path.lineTo(s * 0.58, s * 0.8)
        path.lineTo(s * 0.42, s * 0.72)
        path.lineTo(s * 0.42, s * 0.54)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "sort":
        line(0.18, 0.3, 0.6, 0.3)
        line(0.18, 0.5, 0.48, 0.5)
        line(0.18, 0.7, 0.36, 0.7)
        line(0.76, 0.24, 0.76, 0.78)
        line(0.66, 0.66, 0.76, 0.78)
        line(0.86, 0.66, 0.76, 0.78)
    elif name == "chevron":
        line(0.4, 0.3, 0.6, 0.5)
        line(0.6, 0.5, 0.4, 0.7)
    elif name == "more":
        p.setBrush(QColor(color))
        p.setPen(Qt.NoPen)
        for xx in (0.25, 0.5, 0.75):
            p.drawEllipse(QPointF(xx * s, s / 2), s * 0.07, s * 0.07)
    elif name == "sync":
        rect = QRectF(s * 0.2, s * 0.2, s * 0.6, s * 0.6)
        p.drawArc(rect, 30 * 16, 150 * 16)
        p.drawArc(rect, 210 * 16, 150 * 16)
        line(0.24, 0.24, 0.24, 0.42)
        line(0.24, 0.42, 0.42, 0.42)
        line(0.76, 0.76, 0.76, 0.58)
        line(0.76, 0.58, 0.58, 0.58)
    elif name == "history":
        p.drawEllipse(QPointF(s / 2, s / 2), s * 0.32, s * 0.32)
        line(0.5, 0.32, 0.5, 0.5)
        line(0.5, 0.5, 0.63, 0.6)
    elif name == "branch":
        p.drawEllipse(QPointF(s * 0.32, s * 0.22), s * 0.08, s * 0.08)
        p.drawEllipse(QPointF(s * 0.32, s * 0.78), s * 0.08, s * 0.08)
        p.drawEllipse(QPointF(s * 0.7, s * 0.34), s * 0.08, s * 0.08)
        line(0.32, 0.3, 0.32, 0.7)
        path = QPainterPath(QPointF(s * 0.7, s * 0.42))
        path.cubicTo(QPointF(s * 0.7, s * 0.6), QPointF(s * 0.32, s * 0.5), QPointF(s * 0.32, s * 0.66))
        p.drawPath(path)
    elif name == "changes":
        path = QPainterPath()
        path.moveTo(s * 0.25, s * 0.75)
        path.lineTo(s * 0.3, s * 0.58)
        path.lineTo(s * 0.65, s * 0.23)
        path.lineTo(s * 0.77, s * 0.35)
        path.lineTo(s * 0.42, s * 0.7)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "cloud":
        path = QPainterPath()
        path.moveTo(s * 0.3, s * 0.72)
        path.cubicTo(s * 0.05, s * 0.72, s * 0.05, s * 0.4, s * 0.3, s * 0.42)
        path.cubicTo(s * 0.32, s * 0.18, s * 0.68, s * 0.18, s * 0.7, s * 0.4)
        path.cubicTo(s * 0.95, s * 0.4, s * 0.95, s * 0.72, s * 0.7, s * 0.72)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "lock":
        p.drawRoundedRect(QRectF(s * 0.22, s * 0.45, s * 0.56, s * 0.38), s * 0.06, s * 0.06)
        path = QPainterPath(QPointF(s * 0.34, s * 0.45))
        path.lineTo(s * 0.34, s * 0.33)
        path.arcTo(QRectF(s * 0.34, s * 0.15, s * 0.32, s * 0.36), 180, -180)
        path.lineTo(s * 0.66, s * 0.45)
        p.drawPath(path)
        line(0.5, 0.58, 0.5, 0.7)
    elif name == "key":
        p.drawEllipse(QPointF(s * 0.34, s * 0.5), s * 0.15, s * 0.15)
        line(0.49, 0.5, 0.84, 0.5)
        line(0.72, 0.5, 0.72, 0.64)
        line(0.82, 0.5, 0.82, 0.6)
    elif name == "chart":
        line(0.16, 0.84, 0.84, 0.84)
        line(0.28, 0.84, 0.28, 0.56)
        line(0.44, 0.84, 0.44, 0.32)
        line(0.6, 0.84, 0.6, 0.48)
        line(0.76, 0.84, 0.76, 0.2)
    elif name == "phone":
        p.drawRoundedRect(QRectF(s * 0.3, s * 0.14, s * 0.4, s * 0.72), s * 0.08, s * 0.08)
        line(0.45, 0.76, 0.55, 0.76)
    elif name == "shield":
        path = QPainterPath(QPointF(s * 0.5, s * 0.14))
        path.lineTo(s * 0.8, s * 0.25)
        path.cubicTo(QPointF(s * 0.8, s * 0.6), QPointF(s * 0.65, s * 0.76), QPointF(s * 0.5, s * 0.86))
        path.cubicTo(QPointF(s * 0.35, s * 0.76), QPointF(s * 0.2, s * 0.6), QPointF(s * 0.2, s * 0.25))
        path.closeSubpath()
        p.drawPath(path)
    elif name in ("eye", "eye_off"):
        if name == "eye_off":
            line(0.16, 0.84, 0.84, 0.16)
        path = QPainterPath(QPointF(s * 0.12, s * 0.5))
        path.quadTo(QPointF(s * 0.5, s * 0.12), QPointF(s * 0.88, s * 0.5))
        path.quadTo(QPointF(s * 0.5, s * 0.88), QPointF(s * 0.12, s * 0.5))
        p.drawPath(path)
        p.drawEllipse(QPointF(s / 2, s / 2), s * 0.11, s * 0.11)
    elif name == "send":
        path = QPainterPath(QPointF(s * 0.14, s * 0.48))
        path.lineTo(s * 0.86, s * 0.18)
        path.lineTo(s * 0.68, s * 0.84)
        path.lineTo(s * 0.46, s * 0.6)
        path.closeSubpath()
        p.drawPath(path)
        line(0.46, 0.6, 0.86, 0.18)
    elif name == "palette":
        path = QPainterPath(QPointF(s * 0.5, s * 0.15))
        path.cubicTo(QPointF(s * 0.1, s * 0.15), QPointF(s * 0.1, s * 0.85), QPointF(s * 0.5, s * 0.85))
        path.cubicTo(QPointF(s * 0.62, s * 0.85), QPointF(s * 0.6, s * 0.7), QPointF(s * 0.66, s * 0.66))
        path.cubicTo(QPointF(s * 0.74, s * 0.6), QPointF(s * 0.88, s * 0.66), QPointF(s * 0.86, s * 0.48))
        path.cubicTo(QPointF(s * 0.84, s * 0.26), QPointF(s * 0.68, s * 0.15), QPointF(s * 0.5, s * 0.15))
        p.drawPath(path)
        p.setBrush(QColor(color))
        for qx, qy in ((0.34, 0.4), (0.5, 0.3), (0.66, 0.4), (0.34, 0.6)):
            p.drawEllipse(QPointF(qx * s, qy * s), s * 0.04, s * 0.04)
    elif name == "info":
        p.drawEllipse(QPointF(s / 2, s / 2), s * 0.36, s * 0.36)
        line(0.5, 0.46, 0.5, 0.7)
        p.setBrush(QColor(color))
        p.drawEllipse(QPointF(s * 0.5, s * 0.33), s * 0.02, s * 0.02)
    elif name == "globe":
        c = QPointF(s / 2, s / 2)
        p.drawEllipse(c, s * 0.36, s * 0.36)
        p.drawEllipse(c, s * 0.15, s * 0.36)
        line(0.14, 0.5, 0.86, 0.5)
        line(0.2, 0.32, 0.8, 0.32)
        line(0.2, 0.68, 0.8, 0.68)
    elif name == "book":
        path = QPainterPath(QPointF(s * 0.5, s * 0.3))
        path.cubicTo(QPointF(s * 0.38, s * 0.22), QPointF(s * 0.24, s * 0.22), QPointF(s * 0.14, s * 0.26))
        path.lineTo(s * 0.14, s * 0.78)
        path.cubicTo(QPointF(s * 0.24, s * 0.74), QPointF(s * 0.38, s * 0.74), QPointF(s * 0.5, s * 0.82))
        path.cubicTo(QPointF(s * 0.62, s * 0.74), QPointF(s * 0.76, s * 0.74), QPointF(s * 0.86, s * 0.78))
        path.lineTo(s * 0.86, s * 0.26)
        path.cubicTo(QPointF(s * 0.76, s * 0.22), QPointF(s * 0.62, s * 0.22), QPointF(s * 0.5, s * 0.3))
        p.drawPath(path)
        line(0.5, 0.3, 0.5, 0.82)
    elif name == "github":
        p.drawEllipse(QPointF(s / 2, s / 2), s * 0.36, s * 0.36)
        path = QPainterPath(QPointF(s * 0.4, s * 0.85))
        path.lineTo(s * 0.4, s * 0.68)
        path.cubicTo(QPointF(s * 0.26, s * 0.64), QPointF(s * 0.26, s * 0.4), QPointF(s * 0.36, s * 0.36))
        path.lineTo(s * 0.36, s * 0.26)
        path.lineTo(s * 0.44, s * 0.32)
        path.lineTo(s * 0.56, s * 0.32)
        path.lineTo(s * 0.64, s * 0.26)
        path.lineTo(s * 0.64, s * 0.36)
        path.cubicTo(QPointF(s * 0.74, s * 0.4), QPointF(s * 0.74, s * 0.64), QPointF(s * 0.6, s * 0.68))
        path.lineTo(s * 0.6, s * 0.85)
        p.drawPath(path)
    elif name == "warn":
        path = QPainterPath(QPointF(s * 0.5, s * 0.16))
        path.lineTo(s * 0.88, s * 0.82)
        path.lineTo(s * 0.12, s * 0.82)
        path.closeSubpath()
        p.drawPath(path)
        line(0.5, 0.42, 0.5, 0.6)
        line(0.5, 0.7, 0.5, 0.71)
    elif name == "external":
        p.drawRoundedRect(QRectF(s * 0.18, s * 0.3, s * 0.52, s * 0.52), s * 0.06, s * 0.06)
        line(0.5, 0.5, 0.84, 0.16)
        line(0.6, 0.16, 0.84, 0.16)
        line(0.84, 0.16, 0.84, 0.4)
    elif name == "database":
        p.drawEllipse(QRectF(s * 0.2, s * 0.14, s * 0.6, s * 0.2))
        line(0.2, 0.24, 0.2, 0.76)
        line(0.8, 0.24, 0.8, 0.76)
        p.drawArc(QRectF(s * 0.2, s * 0.4, s * 0.6, s * 0.2), 180 * 16, 180 * 16)
        p.drawArc(QRectF(s * 0.2, s * 0.66, s * 0.6, s * 0.2), 180 * 16, 180 * 16)
    elif name == "trash":
        line(0.18, 0.28, 0.82, 0.28)
        line(0.4, 0.28, 0.42, 0.16)
        line(0.42, 0.16, 0.58, 0.16)
        line(0.58, 0.16, 0.6, 0.28)
        path = QPainterPath(QPointF(s * 0.26, s * 0.28))
        path.lineTo(s * 0.3, s * 0.84)
        path.lineTo(s * 0.7, s * 0.84)
        path.lineTo(s * 0.74, s * 0.28)
        p.drawPath(path)
        line(0.44, 0.42, 0.44, 0.7)
        line(0.56, 0.42, 0.56, 0.7)
    elif name == "check":
        line(0.22, 0.52, 0.42, 0.72)
        line(0.42, 0.72, 0.8, 0.3)
    elif name == "qr":
        for qx, qy in ((0.16, 0.16), (0.58, 0.16), (0.16, 0.58)):
            p.drawRect(QRectF(qx * s, qy * s, s * 0.26, s * 0.26))
        p.setBrush(QColor(color))
        for qx, qy in ((0.6, 0.6), (0.74, 0.74), (0.6, 0.78), (0.78, 0.6)):
            p.drawRect(QRectF(qx * s, qy * s, s * 0.06, s * 0.06))
    elif name == "sun":
        p.drawEllipse(QPointF(s / 2, s / 2), s * 0.17, s * 0.17)
        for i in range(8):
            a = i * math.pi / 4
            ca, sa = math.cos(a), math.sin(a)
            line(0.5 + 0.28 * ca, 0.5 + 0.28 * sa, 0.5 + 0.38 * ca, 0.5 + 0.38 * sa)
    elif name == "moon":
        full = QPainterPath()
        full.addEllipse(QPointF(s * 0.5, s * 0.5), s * 0.34, s * 0.34)
        bite = QPainterPath()
        bite.addEllipse(QPointF(s * 0.68, s * 0.34), s * 0.28, s * 0.28)
        p.drawPath(full.subtracted(bite))
    p.end()
    return pm if raw else QIcon(pm)
