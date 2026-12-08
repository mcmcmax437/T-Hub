"""Страница «Статистика» — только для администратора (ключ введён в Настройках).

Раздел виден, только когда в приложение вошли Telegram-аккаунтом администратора и сервер это
подтвердил (см. tgvc/admin.py). Данные — GET /v1/stats с токеном сессии.
"""

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea,
                               QSizePolicy, QVBoxLayout, QWidget)

from .. import admin
from ..i18n import tr
from . import theme
from .painting import icon

PERIODS = ((7, "7 дней"), (30, "30 дней"), (90, "90 дней"), (365, "Год"))

# понятные названия событий и их параметров (иначе показывается как есть)
FEATURES = {
    "commit": "Сохранение версии", "push": "Отправка в Telegram", "pull": "Получение из Telegram",
    "clone": "Скачивание проекта", "project_create": "Новый проект", "delete_version": "Удаление версии",
    "restore_version": "Восстановление версии", "autosync_toggle": "Автосинхронизация вкл/выкл",
    "autosync_run": "Автосинхронизация сработала", "theme_switch": "Смена темы",
    "folder_filter": "Фильтр в папке", "folder_sort": "Сортировка в папке", "upload_stopped": "Остановка загрузки",
    "pro_activated": "Активация Pro",
    "report_sent": "Отчёт о проблеме",
}


def _label(text: str, name: str = "") -> QLabel:
    lab = QLabel(text)
    if name:
        lab.setObjectName(name)
    lab.setWordWrap(True)
    return lab


def _card(title: str) -> tuple[QFrame, QVBoxLayout]:
    c = QFrame()
    c.setObjectName("settingsCard")
    lay = QVBoxLayout(c)
    lay.setContentsMargins(18, 14, 18, 14)
    lay.setSpacing(8)
    lay.addWidget(_label(title, "cardTitle"))
    return c, lay


class Tile(QFrame):
    """KPI: крупное число и подпись."""

    def __init__(self, title: str):
        super().__init__()
        self.setObjectName("settingsCard")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(2)
        self.value = QLabel("—")
        f = self.value.font()
        f.setPointSizeF(19)
        f.setWeight(QFont.DemiBold)
        self.value.setFont(f)
        lay.addWidget(self.value)
        lay.addWidget(_label(title, "muted"))

    def set(self, v):
        self.value.setText(str(v))


class DailyChart(QWidget):
    """Активные установки по дням (столбцы) и запуски (линия)."""

    def __init__(self):
        super().__init__()
        self.data: list = []
        self.setMinimumHeight(190)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_data(self, daily: list):
        self.data = daily or []
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(34, 8, -8, -22)
        muted = QColor(theme.MUTED)
        p.setPen(QPen(QColor(theme.BORDER), 1))
        for i in range(5):
            y = r.top() + r.height() * i / 4
            p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
        if not self.data:
            p.setPen(muted)
            p.drawText(r, Qt.AlignCenter, tr("Пока нет данных за этот период."))
            return
        top = max(max(d[1] for d in self.data), max(d[2] for d in self.data), 1)
        top = max(4, ((top + 3) // 4) * 4)
        f = p.font()
        f.setPointSizeF(8)
        p.setFont(f)
        p.setPen(muted)
        for i in range(5):
            y = r.top() + r.height() * i / 4
            p.drawText(QRectF(0, y - 8, 30, 16), Qt.AlignRight | Qt.AlignVCenter, str(top - top * i // 4))
        n = len(self.data)
        step = r.width() / n
        bw = max(2.0, min(22.0, step * 0.62))
        accent = QColor(theme.ACCENT)
        bar = QColor(accent)
        bar.setAlpha(150)
        p.setPen(Qt.NoPen)
        p.setBrush(bar)
        pts = []
        for i, (_day, active, launches) in enumerate(self.data):
            cx = r.left() + step * (i + 0.5)
            h = r.height() * active / top
            p.drawRoundedRect(QRectF(cx - bw / 2, r.bottom() - h, bw, h), 2, 2)
            pts.append(QPointF(cx, r.bottom() - r.height() * launches / top))
        path = QPainterPath(pts[0])
        for pt in pts[1:]:
            path.lineTo(pt)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(theme.YELLOW), 2))
        p.drawPath(path)
        p.setPen(muted)
        every = max(1, n // 8)
        for i, d in enumerate(self.data):
            if i % every == 0 or i == n - 1:
                cx = r.left() + step * (i + 0.5)
                p.drawText(QRectF(cx - 30, r.bottom() + 4, 60, 16), Qt.AlignCenter, str(d[0])[5:])


class Bars(QWidget):
    """Горизонтальные полосы «название — значение»."""

    ROW = 24

    def __init__(self):
        super().__init__()
        self.rows: list[tuple[str, int, str]] = []
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_rows(self, rows: list[tuple[str, int, str]]):
        self.rows = rows
        self.setFixedHeight(max(1, len(rows)) * self.ROW + 4)
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        if not self.rows:
            p.setPen(QColor(theme.MUTED))
            p.drawText(QRectF(0, 0, w, self.ROW), Qt.AlignLeft | Qt.AlignVCenter, tr("Нет данных"))
            return
        top = max(v for _, v, _ in self.rows) or 1
        name_w = min(220.0, w * 0.42)
        val_w = 70.0
        bar_w = max(10.0, w - name_w - val_w - 12)
        fill = QColor(theme.ACCENT)
        fill.setAlpha(170)
        track = QColor(theme.BORDER)
        fm = p.fontMetrics()
        for i, (name, v, val_text) in enumerate(self.rows):
            y = i * self.ROW
            p.setPen(QColor(theme.TEXT))
            p.drawText(QRectF(0, y, name_w - 8, self.ROW), Qt.AlignLeft | Qt.AlignVCenter,
                       fm.elidedText(name, Qt.ElideRight, int(name_w - 8)))
            br = QRectF(name_w, y + 7, bar_w, self.ROW - 14)
            p.setPen(Qt.NoPen)
            p.setBrush(track)
            p.drawRoundedRect(br, 4, 4)
            p.setBrush(fill)
            p.drawRoundedRect(QRectF(br.left(), br.top(), max(4.0, bar_w * v / top), br.height()), 4, 4)
            p.setPen(QColor(theme.MUTED))
            p.drawText(QRectF(name_w + bar_w + 8, y, val_w, self.ROW), Qt.AlignRight | Qt.AlignVCenter, val_text)


def _country_name(code: str) -> str:
    """«PL» → «Poland · PL» (флаги-эмодзи Windows не рисует)."""
    code = (code or "").upper()
    if len(code) != 2 or not code.isalpha():
        return tr("Неизвестно")
    try:
        from PySide6.QtCore import QLocale
        terr = QLocale.codeToTerritory(code)
        if terr != QLocale.AnyTerritory:
            return f"{QLocale.territoryToString(terr)} · {code}"
    except Exception:  # noqa: BLE001
        pass
    return code


class StatsPage(QWidget):
    access_lost = Signal()   # токен истёк или отозван — скрыть раздел
    _cache: dict = {}  # дни → (данные, время): переживает перестройку окна при смене темы

    def __init__(self):
        super().__init__()
        self.setObjectName("page")
        self._loaded_for = None
        self._busy = False
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        head = QHBoxLayout()
        head.setContentsMargins(24, 16, 24, 12)
        head.setSpacing(10)
        ic = QLabel()
        ic.setPixmap(icon("chart", theme.TEXT, 22).pixmap(22, 22))
        head.addWidget(ic)
        head.addWidget(_label(tr("Статистика"), "title"))
        head.addStretch(1)
        self.status = _label("", "muted")
        self.status.setWordWrap(False)
        head.addWidget(self.status)
        self.period = QComboBox()
        for days, text in PERIODS:
            self.period.addItem(tr(text), days)
        self.period.setCurrentIndex(1)
        self.period.currentIndexChanged.connect(lambda _=0: self.load(force=True))
        head.addWidget(self.period)
        self.btn_refresh = QPushButton(tr("Обновить"))
        self.btn_refresh.setIcon(icon("sync", theme.TEXT, 16))
        self.btn_refresh.clicked.connect(lambda: self.load(force=True))
        head.addWidget(self.btn_refresh)
        outer.addLayout(head)
        line = QFrame()
        line.setObjectName("separator")
        outer.addWidget(line)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body = QWidget()
        body.setObjectName("page")
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)
        lay = QVBoxLayout(body)
        lay.setContentsMargins(24, 18, 24, 24)
        lay.setSpacing(16)

        tiles = QGridLayout()
        tiles.setSpacing(12)
        self.tiles = {}
        spec = (("installs_total", "Установок всего"), ("installs_new", "Новых за период"),
                ("active_1d", "Активны сегодня"), ("active_7d", "Активны за 7 дней"),
                ("active_30d", "Активны за 30 дней"), ("launches", "Запусков за период"),
                ("launches_per_user_week", "Запусков на человека в неделю"),
                ("avg_session_min", "Среднее время в приложении, мин"))
        for i, (key, title) in enumerate(spec):
            t = Tile(tr(title))
            self.tiles[key] = t
            tiles.addWidget(t, i // 4, i % 4)
        lay.addLayout(tiles)

        c, cl = _card(tr("Активность по дням"))
        cl.addWidget(_label(tr("Столбцы — активные установки, линия — запуски."), "muted"))
        self.chart = DailyChart()
        cl.addWidget(self.chart)
        lay.addWidget(c)

        grid = QGridLayout()
        grid.setSpacing(16)
        self.bars = {}
        for i, (key, title) in enumerate((("countries", "Страны"), ("features", "Использование функций"),
                                          ("errors", "Ошибки"), ("app_version", "Версии T-Hub"),
                                          ("os", "Системы"), ("lang", "Языки интерфейса"),
                                          ("theme", "Темы"), ("breakdown", "Объёмы и режимы"))):
            card, cl = _card(tr(title))
            if key == "features":
                cl.addWidget(_label(tr("Сколько раз / сколько пользователей"), "muted"))
            b = QVBoxLayout() if key == "breakdown" else Bars()
            if key == "breakdown":
                self.breakdown_box = b
                cl.addLayout(b)
            else:
                cl.addWidget(b)
                self.bars[key] = b
            cl.addStretch(1)
            grid.addWidget(card, i // 2, i % 2)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        lay.addLayout(grid)
        lay.addStretch(1)

    # ---- загрузка ---------------------------------------------------------------------------

    def load(self, force: bool = False):
        days = self.period.currentData()
        if not admin.is_admin() or self._busy or (not force and self._loaded_for == days):
            return
        if not force and days in self._cache:
            data, when = self._cache[days]
            self._loaded_for = days
            self.show_data(data)
            self.status.setText(tr("Обновлено в {time}", time=when))
            return
        from .ads import run_bg
        self._busy = True
        self.btn_refresh.setEnabled(False)
        self.status.setText(tr("Загрузка…"))
        run_bg(lambda: admin.fetch_stats(days), lambda res, err: self._loaded(days, res, err))

    def _loaded(self, days, res, err):
        self._busy = False
        self.btn_refresh.setEnabled(True)
        if err:
            self.status.setText(str(err))
            if not admin.is_admin():
                self._cache.clear()
                self.access_lost.emit()
            return
        self._loaded_for = days
        self.show_data(res)
        from datetime import datetime
        when = datetime.now().strftime("%H:%M")
        self._cache[days] = (res, when)
        self.status.setText(tr("Обновлено в {time}", time=when))

    def show_data(self, d: dict):
        for key, t in self.tiles.items():
            v = d.get(key, 0)
            t.set(f"{v:g}" if isinstance(v, float) else v)
        self.chart.set_data(d.get("daily", []))
        self.bars["countries"].set_rows([(_country_name(c), n, str(n)) for c, n in d.get("countries", [])])
        self.bars["features"].set_rows([(tr(FEATURES.get(name, name)), n, f"{n} / {u}")
                                        for name, n, u in d.get("features", [])])
        self.bars["errors"].set_rows([(name, n, str(n)) for name, n in d.get("errors", [])])
        for key in ("app_version", "os", "lang", "theme"):
            self.bars[key].set_rows([(str(v or "—"), n, str(n)) for v, n in d.get(key, [])])
        while self.breakdown_box.count():
            w = self.breakdown_box.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        any_rows = False
        for event, props in (d.get("breakdown") or {}).items():
            for prop, rows in props.items():
                if not rows:
                    continue
                any_rows = True
                title = f"{tr(FEATURES.get(event, event))} · {prop}"
                self.breakdown_box.addWidget(_label(title, "muted"))
                b = Bars()
                b.set_rows([(str(v), n, str(n)) for v, n in rows])
                self.breakdown_box.addWidget(b)
        if not any_rows:
            self.breakdown_box.addWidget(_label(tr("Нет данных"), "muted"))
