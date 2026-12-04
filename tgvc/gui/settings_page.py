"""Страница настроек: Telegram, синхронизация, проекты, оформление, о программе, данные."""

import os
import shutil
from pathlib import Path

from PySide6.QtCore import QRectF, QSize, Qt, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QPainter
from PySide6.QtWidgets import (QAbstractButton, QButtonGroup, QComboBox, QFileDialog, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QVBoxLayout, QWidget)

from .. import __version__, config
from . import dialogs, theme
from .common import APP_NAME, human_size
from .painting import icon

REPO_URL = "https://github.com/mcmcmax437/T-Hub"
LINKS = (("book", "Документация", REPO_URL + "#readme"),
         ("github", "GitHub", REPO_URL),
         ("warn", "Сообщить о проблеме", REPO_URL + "/issues/new"))

SORTS = (("recent", "Недавно открытые"), ("name", "По названию"), ("modified", "По дате изменения"))


def default_projects_dir() -> str:
    d = config.load_config().get("projects_dir")
    if d and Path(d).is_dir():
        return d
    docs = Path.home() / "Documents"
    return str(docs if docs.is_dir() else Path.home())


def setting(key: str, default=None):
    return config.load_config().get(key, default)


def set_setting(key: str, value) -> None:
    cfg = config.load_config()
    cfg[key] = value
    config.save_config(cfg)


def dir_size(path: Path) -> int:
    total = 0
    for root, _dirs, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


class Switch(QAbstractButton):
    """Переключатель вкл/выкл."""

    def __init__(self, checked: bool = False, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(42, 24)

    def sizeHint(self):
        return QSize(42, 24)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        on = self.isChecked()
        p.setPen(Qt.NoPen if on else QColor(theme.BORDER_HOVER))
        p.setBrush(QColor(theme.ACCENT if on else theme.INPUT))
        p.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 12, 12)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#ffffff" if on else theme.MUTED))
        d = self.height() - 8
        x = self.width() - d - 4 if on else 4
        p.drawEllipse(QRectF(x, 4, d, d))
        p.end()


def _label(text: str, name: str = "") -> QLabel:
    lbl = QLabel(text)
    if name:
        lbl.setObjectName(name)
    lbl.setWordWrap(True)
    return lbl


class Card(QFrame):
    """Карточка раздела: иконка, заголовок, подзаголовок и строки настроек."""

    def __init__(self, ic: str, title: str, subtitle: str = ""):
        super().__init__()
        self.setObjectName("settingsCard")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 14)
        lay.setSpacing(0)
        head = QHBoxLayout()
        head.setSpacing(14)
        tile = QLabel()
        tile.setObjectName("iconTile")
        tile.setFixedSize(38, 38)
        tile.setAlignment(Qt.AlignCenter)
        tile.setPixmap(icon(ic, theme.TEXT, 20).pixmap(20, 20))
        head.addWidget(tile, 0, Qt.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(1)
        col.addWidget(_label(title, "cardTitle"))
        if subtitle:
            col.addWidget(_label(subtitle, "muted"))
        head.addLayout(col, 1)
        lay.addLayout(head)
        self.rows = QVBoxLayout()
        self.rows.setSpacing(0)
        self.rows.setContentsMargins(52, 8, 0, 0)
        lay.addLayout(self.rows)

    def row(self, title: str, widget: QWidget | None = None, hint: str = "", sep: bool = True) -> QHBoxLayout:
        if sep and self.rows.count():
            line = QFrame()
            line.setObjectName("separator")
            self.rows.addWidget(line)
        r = QHBoxLayout()
        r.setContentsMargins(0, 10, 0, 10)
        r.setSpacing(12)
        col = QVBoxLayout()
        col.setSpacing(1)
        col.addWidget(_label(title))
        if hint:
            h = _label(hint, "muted")
            h.setStyleSheet("font-size: 9pt;")
            col.addWidget(h)
        r.addLayout(col, 1)
        if widget is not None:
            r.addWidget(widget, 0, Qt.AlignVCenter)
        self.rows.addLayout(r)
        return r

    def add(self, w: QWidget):
        self.rows.addWidget(w)


class SettingsPage(QWidget):
    logout = Signal()
    reconnect = Signal()
    reset_requested = Signal()
    projects_changed = Signal()      # сортировка / папка по умолчанию
    view_changed = Signal()          # показ расширений файлов
    restart_requested = Signal()

    def __init__(self, worker):
        super().__init__()
        self.setObjectName("page")
        self.worker = worker
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        head = QHBoxLayout()
        head.setContentsMargins(24, 16, 24, 12)
        ic = QLabel()
        ic.setPixmap(icon("gear", theme.TEXT, 22).pixmap(22, 22))
        head.addWidget(ic)
        head.addWidget(_label("Настройки", "title"))
        head.addStretch(1)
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
        grid = QGridLayout(body)
        grid.setContentsMargins(24, 18, 24, 24)
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(16)
        left, right = QVBoxLayout(), QVBoxLayout()
        left.setSpacing(16)
        right.setSpacing(16)
        grid.addLayout(left, 0, 0)
        grid.addLayout(right, 0, 1)
        grid.setColumnStretch(0, 3)
        grid.setColumnStretch(1, 2)

        left.addWidget(self._telegram_card())
        left.addWidget(self._sync_card())
        left.addWidget(self._projects_card())
        left.addWidget(self._appearance_card())
        left.addStretch(1)
        right.addWidget(self._about_card())
        right.addWidget(self._data_card())
        right.addStretch(1)

    # ---- Telegram ---------------------------------------------------------------------

    def _telegram_card(self) -> Card:
        c = Card("send", "Telegram", "Подключение к аккаунту, в «Избранном» которого хранятся проекты")
        box = QFrame()
        box.setObjectName("insetBox")
        bl = QHBoxLayout(box)
        bl.setContentsMargins(14, 8, 8, 8)
        self.dot = QLabel("●")
        bl.addWidget(self.dot)
        self.account = QLabel("Подключение…")
        bl.addWidget(self.account, 1)
        self.btn_reconnect = QPushButton("  Переподключить")
        self.btn_reconnect.setIcon(icon("sync", theme.TEXT, 16))
        self.btn_reconnect.clicked.connect(self._reconnect)
        bl.addWidget(self.btn_reconnect)
        c.rows.setContentsMargins(52, 12, 0, 4)
        c.add(box)
        out = QPushButton("Выйти из аккаунта")
        out.setObjectName("dangerLink")
        out.setCursor(Qt.PointingHandCursor)
        out.clicked.connect(self.logout.emit)
        r = QHBoxLayout()
        r.setContentsMargins(0, 8, 0, 0)
        r.addWidget(out)
        r.addStretch(1)
        c.rows.addLayout(r)
        return c

    def set_account(self, name: str, connected: bool | None, username: str | None = None):
        who = f"@{username}" if username else name
        if connected:
            self.account.setText(f"Подключено как <b>{who}</b>")
            self.dot.setStyleSheet(f"color: {theme.GREEN};")
        elif connected is None:
            self.account.setText("Вход не выполнен")
            self.dot.setStyleSheet(f"color: {theme.MUTED};")
        else:
            self.account.setText("Нет связи с Telegram")
            self.dot.setStyleSheet(f"color: {theme.RED};")
        self.btn_reconnect.setEnabled(True)

    def _reconnect(self):
        self.btn_reconnect.setEnabled(False)
        self.account.setText("Переподключение…")
        self.dot.setStyleSheet(f"color: {theme.YELLOW};")
        self.reconnect.emit()

    # ---- синхронизация ------------------------------------------------------------------

    def _sync_card(self) -> Card:
        c = Card("sync", "Синхронизация", "Как проекты обмениваются версиями с Telegram")
        self.auto_push = Switch(setting("auto_push", True))
        self.auto_push.toggled.connect(lambda v: set_setting("auto_push", v))
        c.row("Автоотправка", self.auto_push,
              "Сразу отправлять в Telegram после сохранения версии и загрузки файлов", sep=False)
        self.sync_startup = Switch(setting("sync_on_startup", True))
        self.sync_startup.toggled.connect(lambda v: set_setting("sync_on_startup", v))
        c.row("Обновлять при запуске", self.sync_startup,
              "Скачивать новые версии проектов из Telegram, если на компьютере нет несохранённых изменений")
        self.show_cloud = Switch(setting("show_cloud", True))
        self.show_cloud.toggled.connect(lambda v: (set_setting("show_cloud", v), self.projects_changed.emit()))
        c.row("Проекты из Telegram", self.show_cloud,
              "Показывать в списке проекты, которых ещё нет на этом компьютере")
        return c

    # ---- проекты --------------------------------------------------------------------------

    def _projects_card(self) -> Card:
        c = Card("folder", "Проекты", "Поведение по умолчанию и порядок")
        self.dir_btn = QPushButton()
        self.dir_btn.setIcon(icon("folder", theme.TEXT, 16))
        self.dir_btn.setMaximumWidth(220)
        self.dir_btn.clicked.connect(self._choose_dir)
        self._show_dir()
        c.row("Папка для проектов", self.dir_btn, "Сюда по умолчанию создаются и скачиваются проекты", sep=False)
        self.sort = QComboBox()
        for key, text in SORTS:
            self.sort.addItem(text, key)
        self.sort.setCurrentIndex(max(0, [k for k, _ in SORTS].index(setting("project_sort", "recent"))
                                      if setting("project_sort", "recent") in dict(SORTS) else 0))
        self.sort.setMinimumWidth(200)
        self.sort.currentIndexChanged.connect(
            lambda _: (set_setting("project_sort", self.sort.currentData()), self.projects_changed.emit()))
        c.row("Сортировка проектов", self.sort)
        self.show_ext = Switch(setting("show_extensions", True))
        self.show_ext.toggled.connect(lambda v: (set_setting("show_extensions", v), self.view_changed.emit()))
        c.row("Показывать расширения файлов", self.show_ext, "Например «отчёт.pdf» вместо «отчёт»")
        self.author = QLineEdit(setting("author", ""))
        self.author.setMinimumWidth(200)
        self.author.setPlaceholderText("Имя в истории версий")
        self.author.editingFinished.connect(
            lambda: self.author.text().strip() and set_setting("author", self.author.text().strip()))
        c.row("Автор версий", self.author, "Это имя видно в истории версий")
        return c

    def _show_dir(self):
        d = default_projects_dir()
        self.dir_btn.setText("  " + (Path(d).name or d))
        self.dir_btn.setToolTip(d)

    def _choose_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Папка для проектов", default_projects_dir())
        if d:
            set_setting("projects_dir", d)
            self._show_dir()
            self.projects_changed.emit()

    # ---- оформление -----------------------------------------------------------------------

    def _appearance_card(self) -> Card:
        c = Card("palette", "Оформление", "Внешний вид приложения")
        seg = QFrame()
        seg.setObjectName("segment")
        sl = QHBoxLayout(seg)
        sl.setContentsMargins(3, 3, 3, 3)
        sl.setSpacing(2)
        self.theme_group = QButtonGroup(self)
        cur = setting("theme", "system")
        for key, text in (("system", "Системная"), ("light", "Светлая"), ("dark", "Тёмная")):
            b = QPushButton(text)
            b.setObjectName("segmentButton")
            b.setCheckable(True)
            b.setChecked(key == cur)
            b.setProperty("key", key)
            b.setCursor(Qt.PointingHandCursor)
            self.theme_group.addButton(b)
            sl.addWidget(b)
        self.theme_group.buttonClicked.connect(self._theme_clicked)
        c.row("Тема", seg, sep=False)
        self.restart_row = QFrame()
        rl = QHBoxLayout(self.restart_row)
        rl.setContentsMargins(0, 0, 0, 6)
        rl.addWidget(_label("Новая тема применится после перезапуска.", "muted"), 1)
        rb = QPushButton("Перезапустить")
        rb.setObjectName("accent")
        rb.clicked.connect(self.restart_requested.emit)
        rl.addWidget(rb)
        self.restart_row.hide()
        c.add(self.restart_row)
        return c

    def _theme_clicked(self, b):
        key = b.property("key")
        set_setting("theme", key)
        self.restart_row.setVisible(theme.resolve(key) != theme.current)

    # ---- о программе ----------------------------------------------------------------------

    def _about_card(self) -> Card:
        c = Card("info", "О программе")
        c.rows.setContentsMargins(0, 12, 0, 0)
        c.add(_label(APP_NAME, "bigTitle"))
        try:
            from .. import _core
            core = f"Rust-ядро · {_core.threads()} потоков"
        except ImportError:
            core = "Rust-ядро не найдено"
        c.add(_label(f"Версия {__version__}  ·  {core}", "muted"))
        c.rows.addSpacing(8)
        c.add(_label("Контроль версий для ваших файлов прямо в «Избранном» Telegram: проекты, история, "
                     "ветки и синхронизация. Данные шифруются на компьютере.", "muted"))
        c.rows.addSpacing(6)
        for i, (ic, text, url) in enumerate(LINKS):
            if i:
                line = QFrame()
                line.setObjectName("separator")
                c.add(line)
            b = QPushButton(f"  {text}")
            b.setObjectName("listLink")
            b.setIcon(icon(ic, theme.TEXT, 18))
            b.setIconSize(QSize(18, 18))
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(url)
            b.clicked.connect(lambda _=False, u=url: QDesktopServices.openUrl(QUrl(u)))
            r = QHBoxLayout()
            r.setContentsMargins(0, 0, 0, 0)
            r.addWidget(b, 1)
            ext = QLabel()
            ext.setPixmap(icon("external", theme.MUTED, 16).pixmap(16, 16))
            r.addWidget(ext)
            c.rows.addLayout(r)
        return c

    # ---- данные -------------------------------------------------------------------------------

    def _data_card(self) -> Card:
        c = Card("database", "Данные", "Локальные данные приложения и кеш")
        c.rows.setContentsMargins(0, 14, 0, 4)
        self.cache_info = _label("", "muted")
        c.add(self.cache_info)
        c.rows.addSpacing(10)
        b = QPushButton("  Очистить кеш")
        b.setIcon(icon("trash", theme.TEXT, 16))
        b.setMinimumHeight(38)
        b.clicked.connect(self._clear_cache)
        c.add(b)
        c.rows.addSpacing(8)
        r = QPushButton("  Сбросить данные приложения")
        r.setObjectName("dangerOutline")
        r.setIcon(icon("sync", theme.RED, 16))
        r.setMinimumHeight(38)
        r.clicked.connect(self._reset)
        c.add(r)
        c.rows.addSpacing(10)
        row = QHBoxLayout()
        where = _label("Настройки, вход и ключ хранятся в папке данных приложения.", "muted")
        where.setToolTip(str(config.home()))
        row.addWidget(where, 1)
        o = QPushButton("Открыть папку")
        o.setObjectName("flat")
        o.clicked.connect(lambda: os.startfile(str(config.home())))
        row.addWidget(o)
        c.rows.addLayout(row)
        self.update_cache_info()
        return c

    def update_cache_info(self):
        size = dir_size(config.cache_dir())
        self.cache_info.setText(f"Кеш скачанных данных: {human_size(size)}. Его можно удалить — "
                                "при необходимости он скачается из Telegram заново.")

    def _clear_cache(self):
        if not self.worker.idle:
            dialogs.information(self, "Очистка кеша", "Дождитесь окончания текущей операции.")
            return
        size = dir_size(config.cache_dir())
        if dialogs.question(self, "Очистить кеш", f"Удалить кеш ({human_size(size)})? Проекты, версии и "
                            "данные в Telegram не затрагиваются.") != dialogs.QMessageBox.Yes:
            return

        def fn():
            d = config.cache_dir()
            for child in d.iterdir():
                if child.is_dir():
                    shutil.rmtree(child, ignore_errors=True)
                else:
                    try:
                        child.unlink()
                    except OSError:
                        pass

        def ok(_):
            from .cards import thumbs
            thumbs().cache.clear()
            self.update_cache_info()

        self.worker.submit(fn, ok, lambda e: dialogs.warning(self, "Ошибка", str(e)), "Очистка кеша…")

    def _reset(self):
        r = dialogs.question(
            self, "Сбросить данные приложения",
            "Будут удалены настройки, список проектов, кеш и вход в Telegram на этом компьютере. "
            "Приложение перезапустится и попросит войти заново.\n\n"
            "Папки проектов на компьютере и все данные в «Избранном» Telegram останутся.")
        if r == dialogs.QMessageBox.Yes:
            self.reset_requested.emit()
