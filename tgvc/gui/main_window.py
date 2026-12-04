"""Главное окно: боковая панель, проекты (локальные и из Telegram), избранное, настройки."""

import json
import os
import zlib
from pathlib import Path

from PySide6.QtCore import QSettings, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QFileDialog, QFrame, QHBoxLayout,
                               QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox, QProgressBar,
                               QPushButton, QStackedWidget, QToolButton, QVBoxLayout, QWidget)

from .. import __version__, config, sync
from ..repo import DIRNAME, Repo
from . import dialogs, theme
from .browser import ProjectBrowser, files_word, folders_word
from .settings_page import SettingsPage, default_projects_dir
from .cards import CardView
from .common import APP_NAME, friendly_error
from .painting import icon

ICON_PATH = os.path.join(os.path.dirname(__file__), "icon.png")


def _sep() -> QFrame:
    f = QFrame()
    f.setObjectName("separator")
    return f


def _label(text: str, name: str = "") -> QLabel:
    lbl = QLabel(text)
    if name:
        lbl.setObjectName(name)
    return lbl


def project_color(path: str) -> str:
    colors = config.load_config().get("project_colors", {})
    if path in colors:
        return colors[path]
    return theme.DEFAULT_FOLDER_COLORS[zlib.crc32(Path(path).name.encode()) % len(theme.DEFAULT_FOLDER_COLORS)]


def project_info(path: str) -> dict:
    """Имя, id и счётчики проекта — без хеширования файлов (из служебных файлов .tgvc)."""
    d = Path(path) / DIRNAME
    cfg = config.read_json(d / "config.json", {}) or {}
    index = config.read_json(d / "index.json", {}) or {}
    top = {p.split("/", 1)[0] for p in index if "/" in p}
    return {"name": cfg.get("name", Path(path).name), "id": cfg.get("project_id"),
            "files": len(index), "folders": len(top)}


def project_mtime(path: str) -> float:
    try:
        return (Path(path) / DIRNAME / "index.json").stat().st_mtime
    except OSError:
        return 0.0


def startup_sync(worker) -> list[str]:
    """Скачивает новые версии проектов, если это безопасно: ветка выбрана, изменений нет, перемотка вперёд."""
    r, c = worker.remote_and_key()
    quiet = lambda *_: None
    updated = []
    for path in config.known_projects():
        try:
            repo = Repo(Path(path))
            if not repo.cfg.get("head_msg") or not repo.branch or repo.cfg.get("merge_head"):
                continue
            rp = sync.fetch(repo, r, c, log=quiet)
            if rp is None:
                continue
            tip, head = rp.head["refs"].get(repo.branch), repo.head()
            if not tip or tip == head or (head and not repo.is_ancestor(head, tip)):
                continue
            if not repo.status().clean:
                continue
            repo.merge(tip, f"telegram/{repo.branch}")
            updated.append(repo.cfg.get("name", Path(path).name))
        except Exception:  # noqa: BLE001 — один сбойный проект не мешает остальным
            continue
    return updated


class MainWindow(QMainWindow):
    logout_requested = Signal()
    reset_requested = Signal()
    restart_requested = Signal()

    def __init__(self, worker):
        super().__init__()
        self.worker = worker
        self.cloud_projects: list[dict] = []
        self.current: str | None = None
        self.favorites_mode = False
        self.setWindowTitle(APP_NAME)
        self.resize(1320, 840)
        self.setMinimumSize(980, 620)

        central = QWidget()
        central.setObjectName("page")
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_sidebar())

        self.pages = QStackedWidget()
        self.pages.addWidget(self._build_projects_page())
        self.settings = SettingsPage(worker)
        self.settings.logout.connect(self._logout)
        self.settings.reconnect.connect(self.reconnect)
        self.settings.reset_requested.connect(self.reset_requested.emit)
        self.settings.restart_requested.connect(self.restart_requested.emit)
        self.settings.projects_changed.connect(self.reload_projects)
        self.settings.view_changed.connect(lambda: self.browser.refresh_view())
        self._startup_synced = False
        self.pages.addWidget(self.settings)
        root.addWidget(self.pages, 1)

        worker.bridge.busy.connect(self._on_busy)
        worker.bridge.progress.connect(self._on_progress)
        self._msg_timer = QTimer(self)
        self._msg_timer.setSingleShot(True)
        self._msg_timer.timeout.connect(lambda: self.msg_label.setText(""))

        s = QSettings("TGVC", "TGVC")
        if s.value("geometry"):
            self.restoreGeometry(s.value("geometry"))
        self.reload_projects()
        last = s.value("last_project")
        if last and last in config.known_projects():
            self.open_project(last)

    # ---- боковая панель ------------------------------------------------------------------

    def _build_sidebar(self) -> QWidget:
        side = QWidget()
        side.setObjectName("sidebar")
        side.setFixedWidth(256)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(16, 20, 16, 16)
        sl.setSpacing(6)
        logo_row = QHBoxLayout()
        logo = QLabel()
        if os.path.exists(ICON_PATH):
            pm = QPixmap(ICON_PATH).scaled(80, 80, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            pm.setDevicePixelRatio(2)
            logo.setPixmap(pm)
        logo_row.addWidget(logo)
        tl = QVBoxLayout()
        tl.setSpacing(0)
        tl.addWidget(_label(APP_NAME, "title"))
        sub = _label("Контроль версий в Telegram", "muted")
        sub.setStyleSheet("font-size: 8.5pt;")
        tl.addWidget(sub)
        logo_row.addLayout(tl)
        logo_row.addStretch(1)
        sl.addLayout(logo_row)
        sl.addSpacing(10)
        sl.addWidget(_sep())
        sl.addSpacing(10)

        self.nav = QButtonGroup(self)
        for i, (ic, text) in enumerate((("folder", "Проекты"), ("star", "Избранное"), ("gear", "Настройки"))):
            b = QPushButton("  " + text)
            b.setObjectName("navButton")
            b.setIcon(icon(ic, theme.TEXT, 18))
            b.setIconSize(QSize(18, 18))
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            self.nav.addButton(b, i)
            sl.addWidget(b)
        self.nav.button(0).setChecked(True)
        self.nav.idClicked.connect(self._nav)

        sl.addSpacing(10)
        sl.addWidget(_sep())
        sl.addSpacing(10)
        acc = QHBoxLayout()
        av = QLabel()
        if os.path.exists(ICON_PATH):
            pm = QPixmap(ICON_PATH).scaled(76, 76, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            pm.setDevicePixelRatio(2)
            av.setPixmap(pm)
        acc.addWidget(av)
        al = QVBoxLayout()
        al.setSpacing(0)
        self.account_name = _label("Telegram")
        self.account_state = _label("● подключение…", "muted")
        al.addWidget(self.account_name)
        al.addWidget(self.account_state)
        acc.addLayout(al)
        acc.addStretch(1)
        sl.addLayout(acc)
        sl.addStretch(1)

        self.msg_label = _label("", "muted")
        self.msg_label.setWordWrap(True)
        sl.addWidget(self.msg_label)
        self.busy_label = _label("", "muted")
        self.busy_label.setWordWrap(True)
        sl.addWidget(self.busy_label)
        self.progress = QProgressBar()
        self.progress.setFixedHeight(6)
        self.progress.setTextVisible(False)
        self.progress.hide()
        sl.addWidget(self.progress)
        return side

    def set_account(self, name: str, connected: bool | None = True, username: str | None = None):
        self.account_name.setText(name or "Telegram")
        if connected is None:
            self.account_state.setText("● вход не выполнен")
            self.account_state.setStyleSheet(f"color: {theme.MUTED};")
        elif connected:
            self.account_state.setText("● подключено")
            self.account_state.setStyleSheet(f"color: {theme.GREEN};")
        else:
            self.account_state.setText("● нет связи")
            self.account_state.setStyleSheet(f"color: {theme.RED};")
        self.settings.set_account(name, connected, username)
        if connected:
            self.refresh_cloud()
            if not self._startup_synced and config.load_config().get("sync_on_startup", True):
                self._startup_synced = True
                self.worker.submit(lambda: startup_sync(self.worker), self._on_startup_sync, lambda e: None,
                                   "Проверка обновлений в Telegram…")

    def _on_startup_sync(self, updated: list[str]):
        if updated:
            self.show_message("Обновлено из Telegram: " + ", ".join(updated))
            if self.current:
                self.browser.refresh()
            self.reload_projects()

    def reconnect(self):
        def fn():
            self.worker.reset_remote()
            return self.worker.remote().me()

        self.worker.submit(fn, lambda me: self.set_account(me["name"], True, me.get("username")),
                           lambda e: (self.set_account(self.account_name.text(), False),
                                      self.show_message(friendly_error(e), 15000)),
                           "Переподключение к Telegram…")

    def show_message(self, text: str, ms: int = 9000):
        self.msg_label.setText(text)
        self._msg_timer.start(ms)

    def _on_busy(self, busy: bool, label: str):
        if busy and label:
            self.busy_label.setText(label)
            self.progress.setRange(0, 0)
            self.progress.show()
        elif not busy:
            self.busy_label.setText("")
            self.progress.hide()

    def _on_progress(self, label: str, cur: int, total: int):
        if total:
            self.progress.show()
            self.progress.setRange(0, 1000)
            self.progress.setValue(int(cur * 1000 / total))
            self.busy_label.setText(f"{label}: {cur * 100 // total}%  ·  {cur / 1048576:.1f} / {total / 1048576:.1f} МБ")

    def _nav(self, i: int):
        if i == 2:
            self.pages.setCurrentIndex(1)
            return
        self.pages.setCurrentIndex(0)
        self.favorites_mode = i == 1
        self.page_title.setText("Избранное" if self.favorites_mode else "Проекты")
        self.page_icon.setPixmap(icon("star" if self.favorites_mode else "folder", theme.TEXT, 22).pixmap(22, 22))
        self.reload_projects()

    # ---- страница проектов ----------------------------------------------------------------

    def _build_projects_page(self) -> QWidget:
        page = QWidget()
        page.setObjectName("page")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(24, 16, 24, 12)
        lay.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(10)
        self.page_icon = QLabel()
        self.page_icon.setPixmap(icon("folder", theme.TEXT, 22).pixmap(22, 22))
        head.addWidget(self.page_icon)
        self.page_title = _label("Проекты", "title")
        head.addWidget(self.page_title)
        head.addStretch(1)
        self.search = QLineEdit()
        self.search.setObjectName("search")
        self.search.setPlaceholderText(f"Поиск в {APP_NAME}…            Ctrl+K")
        self.search.addAction(icon("search", theme.MUTED, 18), QLineEdit.LeadingPosition)
        self.search.setClearButtonEnabled(True)
        self.search.setFixedWidth(440)
        self.search.textChanged.connect(self._search)
        QShortcut(QKeySequence("Ctrl+K"), self, activated=lambda: (self.search.setFocus(), self.search.selectAll()))
        head.addWidget(self.search)
        head.addStretch(1)
        b_new = QPushButton("  Новый проект")
        b_new.setObjectName("accent")
        b_new.setIcon(icon("plus", "#ffffff", 16))
        b_new.clicked.connect(self.new_project)
        head.addWidget(b_new)
        more = QToolButton()
        more.setObjectName("flat")
        more.setIcon(icon("more", theme.TEXT, 18))
        more.setPopupMode(QToolButton.InstantPopup)
        m = QMenu(self)
        m.addAction("Открыть существующий проект…", self.open_existing)
        m.addAction("Обновить список из Telegram", self.refresh_cloud)
        more.setMenu(m)
        head.addWidget(more)
        lay.addLayout(head)

        self.projects = CardView(auto_height=False, horizontal=True)
        self.projects.setFixedHeight(158)
        self.projects.clicked.connect(self._project_clicked)
        self.projects.delegate.menu_requested.connect(self._project_menu)
        lay.addWidget(self.projects)
        self.no_projects = _label("", "muted")
        self.no_projects.hide()
        lay.addWidget(self.no_projects)
        lay.addWidget(_sep())

        self.content = QStackedWidget()
        empty = QWidget()
        el = QVBoxLayout(empty)
        el.addStretch(1)
        t = _label("Выберите проект или создайте новый", "title")
        t.setAlignment(Qt.AlignCenter)
        el.addWidget(t)
        d = _label("Проект — это папка на компьютере, все версии которой хранятся в вашем «Избранном» Telegram.",
                   "muted")
        d.setAlignment(Qt.AlignCenter)
        el.addWidget(d)
        el.addStretch(2)
        self.content.addWidget(empty)
        self.browser = ProjectBrowser(self.worker)
        self.browser.message.connect(self.show_message)
        self.browser.remove_requested.connect(self._forget)
        self.content.addWidget(self.browser)
        lay.addWidget(self.content, 1)
        return page

    def reload_projects(self):
        cfg = config.load_config()
        favs = set(cfg.get("favorites", []))
        q = self.search.text().strip().lower()
        items, local_ids = [], set()
        paths = config.known_projects()
        order = cfg.get("project_sort", "recent")
        if order == "name":
            paths.sort(key=lambda x: project_info(x)["name"].lower())
        elif order == "modified":
            paths.sort(key=project_mtime, reverse=True)
        for path in paths:
            info = project_info(path)
            local_ids.add(info["id"])
            if self.favorites_mode and path not in favs:
                continue
            if q and q not in info["name"].lower():
                continue
            sub = files_word(info["files"]) + (f"  ·  {folders_word(info['folders'])}" if info["folders"] else "")
            items.append({"kind": "project", "title": info["name"], "subtitle": sub, "path": path,
                          "color": project_color(path), "favorite": path in favs, "accent_select": True,
                          "tooltip": path})
        if cfg.get("show_cloud", True) and not self.favorites_mode:
            for p in self.cloud_projects:
                if p["id"] in local_ids or (q and q not in p["name"].lower()):
                    continue
                items.append({"kind": "cloud", "title": p["name"], "subtitle": "в Telegram · не скачан",
                              "project": p, "color": theme.FOLDER_COLORS[1], "accent_select": True,
                              "tooltip": "Проект есть в «Избранном», но не скачан на этот компьютер"})
        self.projects.set_items(items)
        for i, it in enumerate(items):
            if it.get("path") == self.current:
                self.projects.setCurrentIndex(self.projects.model_.index(i))
        self.projects.setVisible(bool(items))
        if not items:
            self.no_projects.setText("Среди проектов ничего не найдено." if q else
                                     "В избранном пока нет проектов — добавьте их через меню «⋯» на карточке."
                                     if self.favorites_mode else
                                     "Проектов пока нет. Нажмите «Новый проект», чтобы начать.")
        self.no_projects.setVisible(not items)

    def refresh_cloud(self):
        def ok(projects):
            self.cloud_projects = projects
            self.reload_projects()

        self.worker.submit(lambda: sync.list_projects(self.worker.remote()), ok, lambda e: None)

    def _search(self, text: str):
        self.reload_projects()
        self.browser.set_filter(text)

    def _project_clicked(self, index):
        it = index.data(Qt.UserRole + 1)
        if it["kind"] == "project":
            self.open_project(it["path"])
        else:
            self._clone(it["project"])

    def open_project(self, path: str):
        self.current = str(Path(path).resolve())
        QSettings("TGVC", "TGVC").setValue("last_project", self.current)
        config.remember_project(self.current)  # для сортировки «недавно открытые»
        self.content.setCurrentWidget(self.browser)
        self.browser.load(self.current, project_color(self.current))
        self.setWindowTitle(f"{project_info(self.current)['name']} — {APP_NAME}")
        self.reload_projects()

    def _project_menu(self, index, gpos):
        it = index.data(Qt.UserRole + 1)
        m = QMenu(self)
        if it["kind"] == "cloud":
            m.addAction("Скачать проект…", lambda: self._clone(it["project"]))
            m.addAction("Скачать папку или файл…", lambda: self._get_part(it["project"]))
        else:
            path = it["path"]
            m.addAction("Открыть", lambda: self.open_project(path))
            m.addAction("Открыть в проводнике", lambda: os.startfile(path))
            m.addAction("Убрать из избранного" if it["favorite"] else "Добавить в избранное",
                        lambda: self._toggle_favorite(path))
            colors = m.addMenu("Цвет папки")
            for c in theme.FOLDER_COLORS:
                a = colors.addAction(icon("folder", c, 16), "", lambda c=c: self._set_color(path, c))
                a.setIconVisibleInMenu(True)
            m.addSeparator()
            m.addAction("Убрать из списка", lambda: self._forget(path))
        m.exec(gpos)

    def _toggle_favorite(self, path):
        cfg = config.load_config()
        favs = cfg.get("favorites", [])
        cfg["favorites"] = [f for f in favs if f != path] if path in favs else favs + [path]
        config.save_config(cfg)
        self.reload_projects()

    def _set_color(self, path, color):
        cfg = config.load_config()
        cfg.setdefault("project_colors", {})[path] = color
        config.save_config(cfg)
        self.reload_projects()
        if path == self.current:
            self.browser.folder_icon.setPixmap(__import__("tgvc.gui.browser", fromlist=["x"]).folder_pixmap(color))

    def _forget(self, path):
        r = dialogs.question(self, "Убрать из списка",
                                 "Убрать проект из списка? Папка на компьютере и данные в Telegram останутся.")
        if r != QMessageBox.Yes:
            return
        config.forget_project(path)
        if path == self.current:
            self.current = None
            self.content.setCurrentIndex(0)
            self.setWindowTitle(APP_NAME)
        self.reload_projects()

    # ---- создание / открытие / скачивание -------------------------------------------------------

    def new_project(self):
        folder = QFileDialog.getExistingDirectory(self, "Папка проекта (существующая или новая пустая)",
                                                  default_projects_dir())
        if not folder:
            return
        if (Path(folder) / DIRNAME).exists():
            config.remember_project(folder)
            self.open_project(folder)
            return
        name, ok = dialogs.get_text(self, "Новый проект", "Название проекта:", text=Path(folder).name)
        if not ok or not name.strip():
            return
        try:
            Repo.create(Path(folder), name.strip())
        except Exception as e:  # noqa: BLE001
            dialogs.warning(self, "Ошибка", friendly_error(e))
            return
        config.remember_project(folder)
        self.open_project(folder)
        self.show_message("Проект создан. Загрузите файлы или сохраните первую версию.")

    def open_existing(self):
        folder = QFileDialog.getExistingDirectory(self, "Папка проекта", default_projects_dir())
        if not folder:
            return
        try:
            repo = Repo.find(Path(folder))
        except Exception as e:  # noqa: BLE001
            dialogs.warning(self, APP_NAME, friendly_error(e))
            return
        config.remember_project(repo.root)
        self.open_project(str(repo.root))

    def _clone(self, p: dict):
        parent = QFileDialog.getExistingDirectory(self, f"Куда скачать проект «{p['name']}»?",
                                                  default_projects_dir())
        if not parent:
            return
        dest = Path(parent) / p["name"]
        if dest.exists() and any(dest.iterdir()):
            dialogs.warning(self, APP_NAME, f"Папка {dest} уже существует и не пуста.")
            return

        def fn():
            r, c = self.worker.remote_and_key()
            return str(sync.clone(r, c, p["id"], dest, log=lambda *_: None).root)

        def ok(path):
            config.remember_project(path)
            self.open_project(path)
            self.show_message(f"Проект скачан в {path}")

        self.worker.submit(fn, ok, lambda e: dialogs.warning(self, "Ошибка", friendly_error(e)),
                           f"Скачивание «{p['name']}»…")

    def _get_part(self, p: dict):
        path, ok = dialogs.get_text(self, "Скачать часть проекта",
                                        "Путь внутри проекта (например src/app или README.md).\n"
                                        "Пусто — весь проект без истории:")
        if not ok:
            return
        dest = QFileDialog.getExistingDirectory(self, "Куда сохранить?", default_projects_dir())
        if not dest:
            return

        def fn():
            r, c = self.worker.remote_and_key()
            return sync.get(r, c, p["id"], path.strip(), Path(dest), log=lambda *_: None)

        def ok_(n):
            self.show_message(f"Скачано файлов: {n}")
            os.startfile(dest)

        self.worker.submit(fn, ok_, lambda e: dialogs.warning(self, "Ошибка", friendly_error(e)), "Скачивание…")

    # ---- прочее --------------------------------------------------------------------------------

    def _logout(self):
        r = dialogs.question(self, "Выход", "Выйти из аккаунта Telegram на этом компьютере?\n"
                                 "Проекты на компьютере и данные в «Избранном» останутся.")
        if r == QMessageBox.Yes:
            self.logout_requested.emit()

    def closeEvent(self, e):
        QSettings("TGVC", "TGVC").setValue("geometry", self.saveGeometry())
        super().closeEvent(e)
