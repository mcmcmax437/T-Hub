"""Файловый браузер проекта: шапка, навигация по папкам, карточки, загрузка, версии."""

import os
import shutil
import subprocess
import time
from pathlib import Path

from PySide6.QtCore import QFile, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QActionGroup, QKeySequence, QPainter, QPixmap, QShortcut
from PySide6.QtWidgets import (QApplication, QButtonGroup, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel,
                               QMenu, QMessageBox, QPushButton, QScrollArea, QToolButton, QVBoxLayout,
                               QWidget)

from .. import config, sync, telemetry
from ..i18n import plural, tr, tr_msg
from ..errors import DirtyWorktree, ProjectMissing
from ..repo import Repo
from . import dialogs, theme
from .cards import CARD_SIZES, CardView, card_size, set_card_size
from .common import friendly_error, human_size
from .anim_widgets import FillButton
from . import folder_style
from .painting import icon, kind_of, paint_folder
from .changes_panel import ChangesPanel, incoming_outgoing
from .panes import PaneSplitter
from .versions import FileHistoryDialog, VersionsWindow, auto_push

STATE_TEXT = {
    "empty": (tr("версий пока нет"), theme.MUTED),
    "local": (tr("ещё не отправлен в Telegram"), theme.YELLOW),
    "synced": (tr("синхронизировано"), theme.GREEN),
    "ahead": (tr("есть неотправленные версии"), theme.YELLOW),
    "behind": (tr("в Telegram есть новые версии"), theme.LINK),
    "diverged": (tr("разошёлся с Telegram — синхронизируйте"), theme.RED),
    "detached": (tr("открыта старая версия"), theme.YELLOW),
}
_VERSION_CACHE: dict = {}
_INCOMING_CACHE: dict = {}  # (папка, своя версия, версия в Telegram) → (входящие, число исходящих)


def folder_pixmap(color: str, w: int = 52, h: int = 44, emblem: str | None = None) -> QPixmap:
    pm = QPixmap(w * 2, h * 2)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    paint_folder(p, QRectF(1, 1, w - 2, h - 2), color, emblem)
    p.end()
    return pm


SERVICE_NAMES = {"desktop.ini", "thumbs.db"}  # системные файлы Windows — тоже служебные


def is_service(rel: str) -> bool:
    """Служебный/скрытый файл: имя файла или любой папки в пути начинается с точки
    (.tgvcignore, .gitignore, .env, .vscode/…) или это системный файл Windows."""
    parts = rel.split("/")
    return any(p.startswith(".") for p in parts) or parts[-1].lower() in SERVICE_NAMES


def browse_snapshot(root: str) -> dict:
    """Фоновый поток: всё, что нужно для отображения проекта."""
    repo = Repo(Path(root))
    st = repo.status()
    head = repo.head()
    key = (root, head)
    if key not in _VERSION_CACHE:
        if len(_VERSION_CACHE) > 16:
            _VERSION_CACHE.clear()
        _VERSION_CACHE[key] = repo.version_counts() if head else {}
    status = {p: "A" for p in st.added}
    status.update({p: "M" for p in st.modified})
    tip = repo.refs["remote"].get(repo.branch) if repo.branch else None
    ikey = (root, head, tip)
    if ikey not in _INCOMING_CACHE:
        if len(_INCOMING_CACHE) > 16:
            _INCOMING_CACHE.clear()
        _INCOMING_CACHE[ikey] = incoming_outgoing(repo, head, tip)
    incoming, outgoing = _INCOMING_CACHE[ikey]
    return {
        "incoming": incoming, "outgoing": outgoing,
        "name": repo.cfg["name"], "project_id": repo.cfg["project_id"], "branch": repo.branch,
        "head": head, "refs": repo.refs, "merge_head": repo.cfg.get("merge_head"),
        "pushed": bool(repo.cfg.get("head_msg")), "state": repo.sync_state(),
        "files": {rel: (s.st_size, s.st_mtime_ns) for rel, s in repo.last_scan.items()},
        "status": status, "versions": _VERSION_CACHE[key],
        "changes": [("A", p) for p in st.added] + [("M", p) for p in st.modified] + [("D", p) for p in st.deleted],
    }


def files_word(n):
    return plural(n, "файл|файла|файлов")


def folders_word(n):
    return plural(n, "папка|папки|папок")


class ProjectBrowser(QWidget):
    message = Signal(str)
    location_changed = Signal()   # открыта другая папка или изменился список файлов
    remove_requested = Signal(str)
    project_changed = Signal()
    missing = Signal(str)         # папку открытого проекта удалили или переместили

    def __init__(self, worker, parent=None):
        super().__init__(parent)
        self.worker = worker
        self.root: str | None = None
        self.color: str | None = None
        self.snap: dict | None = None
        self.cwd = ""
        self.back_stack: list[str] = []
        self.fwd_stack: list[str] = []
        self.filter = ""
        self._render_key = None
        self._refreshing = False
        self.versions = VersionsWindow(worker, self)
        self.versions.changed.connect(self._done)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        # ---- шапка проекта ----------------------------------------------------------
        head = QHBoxLayout()
        head.setSpacing(10)
        self.folder_icon = QLabel()
        head.addWidget(self.folder_icon)
        tl = QVBoxLayout()
        tl.setSpacing(0)
        self.title = QLabel()
        self.title.setObjectName("bigTitle")
        self.subtitle = QLabel()
        self.subtitle.setObjectName("muted")
        tl.addWidget(self.title)
        tl.addWidget(self.subtitle)
        head.addLayout(tl)
        head.addStretch(1)

        self.branch_box = QComboBox()
        self.branch_box.setMinimumWidth(130)
        self.branch_box.setToolTip(tr("Ветка проекта"))
        self.branch_box.activated.connect(self._branch_selected)
        head.addWidget(self.branch_box)
        self.btn_changes = self._tool("changes", tr("Изменения"), self._toggle_panel, checkable=True)
        self.btn_changes.setToolTip(tr("Панель изменений справа: сохранить версию, скачать новые версии из Telegram"))
        head.addWidget(self.btn_changes)
        self.btn_history = self._tool("history", "", lambda: self.open_versions(1))
        self.btn_history.setToolTip(tr("История версий проекта"))
        head.addWidget(self.btn_history)
        # заливается слева направо, пока идёт проверка / обмен с Telegram
        self.btn_sync = FillButton("sync")
        self.btn_sync.setIconSize(QSize(18, 18))
        self.btn_sync.setText(" " + tr("Синхронизировать"))
        self.btn_sync.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.btn_sync.clicked.connect(lambda: self._remote_op("sync"))
        self.btn_sync.setToolTip(tr("Проверить Telegram: новые версии скачаются только после вашего согласия; "
                                    "свои сохранённые версии отправятся"))
        head.addWidget(self.btn_sync)

        self.view_grid = self._tool("grid", "", None, checkable=True)
        self.view_list = self._tool("list", "", None, checkable=True)
        self.view_grid.setChecked(True)
        grp = QButtonGroup(self)
        grp.addButton(self.view_grid)
        grp.addButton(self.view_list)
        grp.buttonClicked.connect(lambda b: self._set_list_mode(b is self.view_list))
        # размер значков: мелкие … огромные (как «Вид» в проводнике); ещё — Ctrl + колесо мыши
        self.view_size = self._tool("zoom", "", None)
        self.view_size.setPopupMode(QToolButton.InstantPopup)
        self.view_size.setToolTip(tr("Размер значков (Ctrl + колесо мыши)"))
        sm = QMenu(self.view_size)
        sg = QActionGroup(sm)
        for key, _, text in CARD_SIZES:
            a = sm.addAction(tr(text), lambda k=key: self._set_card_size(k))
            a.setCheckable(True)
            a.setData(key)
            sg.addAction(a)
        sm.aboutToShow.connect(lambda: [a.setChecked(a.data() == card_size()) for a in sm.actions()])
        self.view_size.setMenu(sm)
        seg = QHBoxLayout()
        seg.setSpacing(2)
        seg.addWidget(self.view_grid)
        seg.addWidget(self.view_list)
        seg.addWidget(self.view_size)
        head.addLayout(seg)

        self.btn_upload = QPushButton("  " + tr("Загрузить"))
        self.btn_upload.setIcon(icon("upload", theme.TEXT, 18))
        self.btn_upload.setIconSize(QSize(18, 18))
        self.btn_upload.clicked.connect(self.upload_files)
        head.addWidget(self.btn_upload)

        more = QToolButton()
        more.setObjectName("flat")
        more.setIcon(icon("more", theme.TEXT, 18))
        more.setPopupMode(QToolButton.InstantPopup)
        m = QMenu(self)
        m.addAction(tr("Загрузить папку…"), self.upload_folder)
        m.addAction(tr("Новая папка…"), self.new_folder)
        m.addAction(tr("Открыть в проводнике"), lambda: os.startfile(str(Path(self.root) / self.cwd)))
        m.addSeparator()
        m.addAction(tr("Получить из Telegram"), lambda: self._remote_op("pull"))
        m.addAction(tr("Отправить в Telegram"), lambda: self._remote_op("push"))
        m.addSeparator()
        m.addAction(tr("Новая ветка…"), self._new_branch)
        m.addAction(tr("Слить ветку в текущую…"), self._merge_branch)
        m.addAction(tr("Удалить ветку…"), self._delete_branch)
        m.addSeparator()
        m.addAction(tr("Убрать проект из списка"), lambda: self.remove_requested.emit(self.root))
        more.setMenu(m)
        head.addWidget(more)
        lay.addLayout(head)

        # ---- полоса «есть несохранённые изменения» (как в GitHub Desktop) ----------------
        self.changes_bar = QFrame()
        self.changes_bar.setObjectName("changesBar")
        cb = QHBoxLayout(self.changes_bar)
        cb.setContentsMargins(12, 8, 8, 8)
        cb.setSpacing(10)
        cb_icon = QLabel()
        cb_icon.setPixmap(icon("changes", theme.YELLOW, 18).pixmap(18, 18))
        cb.addWidget(cb_icon)
        self.changes_text = QLabel()
        self.changes_text.setTextFormat(Qt.RichText)
        cb.addWidget(self.changes_text, 1)
        review = QPushButton(tr("Просмотреть"))
        review.clicked.connect(lambda: self.open_versions(0))
        cb.addWidget(review)
        self.btn_quick_save = QPushButton()
        self.btn_quick_save.setObjectName("accent")
        self.btn_quick_save.clicked.connect(self.quick_save)
        cb.addWidget(self.btn_quick_save)
        self.changes_bar.hide()
        lay.addWidget(self.changes_bar)

        # ---- навигация ---------------------------------------------------------------
        nav = QHBoxLayout()
        nav.setSpacing(4)
        # путь как в Проводнике: «вверх» + строка пути, у каждой папки › со списком подпапок
        self.btn_up = self._tool("up", "", self.go_up)
        self.btn_up.setObjectName("navArrow")
        QShortcut(QKeySequence("Alt+Up"), self, self.go_up)
        QShortcut(QKeySequence("Backspace"), self, self.go_up).setContext(Qt.WidgetWithChildrenShortcut)
        QShortcut(QKeySequence("Alt+Left"), self, self.go_back)   # история переходов — без кнопок
        QShortcut(QKeySequence("Alt+Right"), self, self.go_forward)
        nav.addWidget(self.btn_up)
        nav.addSpacing(4)
        self.path_bar = QFrame()
        self.path_bar.setObjectName("pathBar")
        pb = QHBoxLayout(self.path_bar)
        pb.setContentsMargins(8, 2, 6, 2)
        pb.setSpacing(0)
        self.path_icon = QLabel()
        pb.addWidget(self.path_icon)
        pb.addSpacing(2)
        self.crumbs = QHBoxLayout()
        self.crumbs.setSpacing(0)
        pb.addLayout(self.crumbs)
        nav.addWidget(self.path_bar)
        nav.addStretch(1)
        # фильтр по типу файлов и сортировка внутри папки
        cfg = config.load_config()
        self.sort_key = cfg.get("folder_sort", "name")
        self.sort_desc = bool(cfg.get("folder_sort_desc", False))
        self.kind_filter = "all"
        self.show_service = bool(cfg.get("show_service_files", False))
        self.btn_service = self._tool("eye", "", self._toggle_service)
        self.btn_service.setObjectName("viewChip")
        self.btn_service.setCheckable(True)
        self._update_service_button()
        self.btn_filter = self._tool("filter", "", None)
        self.btn_filter.setObjectName("viewChip")
        self.btn_filter.setPopupMode(QToolButton.InstantPopup)
        self.btn_filter.setToolTip(tr("Показывать только файлы выбранного типа"))
        self.btn_sort = self._tool("sort", "", None)
        self.btn_sort.setObjectName("viewChip")
        self.btn_sort.setPopupMode(QToolButton.InstantPopup)
        self.btn_sort.setToolTip(tr("Порядок файлов в папке"))
        self._build_view_menus()
        nav.addWidget(self.btn_service)
        nav.addWidget(self.btn_filter)
        nav.addWidget(self.btn_sort)
        files_side = QWidget()
        fl = QVBoxLayout(files_side)
        fl.setContentsMargins(0, 0, 0, 0)
        fl.setSpacing(10)
        fl.addLayout(nav)
        self._files_layout = fl

        # ---- содержимое ---------------------------------------------------------------
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        inner = QWidget()
        inner.setObjectName("page")
        il = QVBoxLayout(inner)
        il.setContentsMargins(0, 0, 0, 0)
        il.setSpacing(4)
        self.folders = CardView()
        self.files = CardView()
        for v in (self.folders, self.files):
            v.doubleClicked.connect(self._activated)
            v.delegate.menu_requested.connect(self._item_menu)
            v.setContextMenuPolicy(Qt.CustomContextMenu)
            v.customContextMenuRequested.connect(lambda pos, v=v: self._context_menu(v, pos))
        self.files.delegate.add_clicked.connect(self.upload_files)
        self.empty = QLabel()
        self.empty.setObjectName("muted")
        self.empty.setAlignment(Qt.AlignCenter)
        self.empty.hide()
        il.addWidget(self.folders)
        il.addWidget(self.files)
        il.addWidget(self.empty)
        il.addStretch(1)
        self.scroll.setWidget(inner)
        fl.addWidget(self.scroll, 1)
        self.panel = ChangesPanel(self)
        self.split = PaneSplitter(Qt.Horizontal)
        self.split.addWidget(files_side)
        self.split.addWidget(self.panel)
        self.split.setStretchFactor(0, 1)
        self.split.setStretchFactor(1, 0)
        files_side.setMinimumWidth(280)
        self.split.splitterMoved.connect(lambda *_: self._save_panel_width())
        lay.addWidget(self.split, 1)
        show_panel = config.load_config().get("changes_panel", True)
        self.panel.setVisible(show_panel)
        self.btn_changes.setChecked(show_panel)
        self._panel_width = int(config.load_config().get("changes_panel_width", 320))
        QTimer.singleShot(0, self._apply_panel_width)

        # изменения в папке проекта: опрос каждые 3 с (в фоне — каждые 6 с) и сразу при возврате в окно.
        # QFileSystemWatcher не используем: в Windows он держит папки открытыми, и их нельзя переименовать.
        self.timer = QTimer(self)
        self.timer.setInterval(3000)
        self.timer.timeout.connect(self._auto_refresh)
        self.timer.start()
        self._fs_debounce = QTimer(self)
        self._fs_debounce.setSingleShot(True)
        self._fs_debounce.setInterval(600)
        self._fs_debounce.timeout.connect(self._fs_refresh)
        self._ticks = 0
        self._alerted = None
        QApplication.instance().applicationStateChanged.connect(self._app_state)

    COMPACT_WIDTH = 940  # уже этого — кнопки в шапке проекта только значками (зона проекта сужена)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._set_compact(self.width() < self.COMPACT_WIDTH)

    def _set_compact(self, on: bool):
        if on == getattr(self, "_compact", False):
            return
        self._compact = on
        style = Qt.ToolButtonIconOnly if on else Qt.ToolButtonTextBesideIcon
        for b in (self.btn_changes, self.btn_sync):
            b.setToolButtonStyle(style)
        self.btn_upload.setText("" if on else "  " + tr("Загрузить"))
        self.btn_upload.setToolTip(tr("Загрузить") if on else "")
        self.branch_box.setMinimumWidth(90 if on else 130)

    # ---- панель изменений справа -------------------------------------------------------------

    def _toggle_panel(self):
        on = not self.panel.isVisible()
        self.panel.setVisible(on)
        self.btn_changes.setChecked(on)
        cfg = config.load_config()
        cfg["changes_panel"] = on
        config.save_config(cfg)
        if on:
            self._apply_panel_width()
            self.panel.update_from(self.snap)
        if self.snap:
            self._update_changes_bar(self.snap)

    def _apply_panel_width(self):
        total = sum(self.split.sizes())
        if total > 0 and self.panel.isVisible():
            w = max(self.panel.minimumWidth(), min(self._panel_width, total - 300))
            self.split.setSizes([total - w, w])

    def _save_panel_width(self):
        if self.panel.isVisible():
            self._panel_width = self.split.sizes()[1]
            cfg = config.load_config()
            cfg["changes_panel_width"] = self._panel_width
            config.save_config(cfg)

    def _tool(self, ic, text, fn, checkable=False) -> QToolButton:
        b = QToolButton()
        b.setIcon(icon(ic, theme.TEXT, 18))
        b.setIconSize(QSize(18, 18))
        if text:
            b.setText(" " + text)
            b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        b.setCheckable(checkable)
        if fn:
            b.clicked.connect(fn)
        return b

    # ---- загрузка проекта -----------------------------------------------------------------

    def load(self, root: str, color: str):
        self.root = root
        self.color = color
        self.snap = None
        self.cwd = ""
        self.back_stack.clear()
        self.fwd_stack.clear()
        self._render_key = None
        if self.kind_filter != "all":  # фильтр — для одной папки/проекта, не переносится в другой
            self.kind_filter = "all"
            self._build_view_menus()
        self.update_header_icon()
        self.title.setText(Path(root).name)
        self.subtitle.setText(tr("загрузка…"))
        self.folders.set_items([])
        self.files.set_items([])
        self.refresh(label=tr("Загрузка проекта…"))
        QTimer.singleShot(1500, self.panel.check)  # открыли проект — спросить Telegram о новых версиях

    def refresh_view(self):
        """Перерисовать карточки (например, после смены настройки показа расширений)."""
        self._render_key = None
        self._render()

    def refresh(self, label: str = ""):
        if not self.root or self._refreshing:
            return
        root = self.root
        if not (Path(root) / ".tgvc" / "config.json").is_file():
            self._project_missing(root)
            return
        self._refreshing = True

        def ok(snap):
            self._refreshing = False
            if root == self.root:
                self._apply(snap)

        def err(e):
            self._refreshing = False
            if isinstance(e, ProjectMissing):
                self._project_missing(root)
            elif label:
                self._error(e)

        self.worker.submit(lambda: browse_snapshot(root), ok, err, label)

    def _project_missing(self, root: str):
        """Папки проекта нет: не опрашивать её дальше и один раз сообщить окну (оно предложит убрать из списка)."""
        if root != self.root:
            return
        self.root = None  # автообновление больше не трогает эту папку
        self.snap = None
        self.subtitle.setText(tr("папка не найдена"))
        self.folders.set_items([])
        self.files.set_items([])
        self.missing.emit(root)

    def _auto_refresh(self):
        if not self.isVisible() or not self.worker.idle:
            return
        self._ticks += 1
        if self.window().isActiveWindow() or self._ticks % 2 == 0:
            self.refresh()

    def _app_state(self, state):
        if state == Qt.ApplicationActive:  # вернулись в приложение — сразу проверить файлы
            self._fs_debounce.start(150)

    def _fs_refresh(self):
        if self.worker.idle:
            self.refresh()
        else:
            self._fs_debounce.start(1000)

    def showEvent(self, e):
        super().showEvent(e)
        self._fs_debounce.start(100)

    def _update_changes_bar(self, snap: dict):
        changes = snap["changes"]
        show = bool(changes) and not snap["merge_head"] and bool(snap["branch"])
        self.changes_bar.setVisible(show and not self.panel.isVisible())  # с панелью полоса не нужна
        if not show:
            self._alerted = None
            return
        names = [p.rsplit("/", 1)[-1] for _, p in changes]
        listed = ", ".join(names[:3]) + (tr(" и ещё {n}", n=len(names) - 3) if len(names) > 3 else "")
        self.changes_text.setText(f"<b>{tr('Есть несохранённые изменения')}</b>  ·  {listed}")
        self.btn_quick_save.setText(tr("Сохранить и отправить") if auto_push() else tr("Сохранить версию"))
        key = tuple(map(tuple, changes))
        if key != self._alerted:  # новые изменения, пока окно в фоне, — мигнуть на панели задач
            self._alerted = key
            if not self.window().isActiveWindow():
                QApplication.alert(self.window(), 0)

    def quick_save(self):
        """Сохранить версию с описанием по списку файлов и (если включено) сразу отправить в Telegram."""
        if not self.snap or not self.snap["changes"]:
            return
        names = [p.rsplit("/", 1)[-1] for _, p in self.snap["changes"]]
        msg = tr("Изменено: {files}", files=", ".join(names[:5]) + (
            tr(" и ещё {n}", n=len(names) - 5) if len(names) > 5 else ""))
        root, push = self.root, auto_push()
        self.btn_quick_save.setEnabled(False)

        def fn():
            repo = Repo(Path(root))
            cid = repo.commit(msg)
            if not cid:
                return tr("Изменений нет.")
            text = tr("Версия {id} сохранена.", id=cid[:10])
            if push and repo.branch:
                r, c = self.worker.remote_and_key()
                text += " " + tr_msg(sync.push(repo, r, c, log=lambda *_: None))
            return text

        def done(text):
            self.btn_quick_save.setEnabled(True)
            self._done(text)

        def fail(e):
            self.btn_quick_save.setEnabled(True)
            self._error(e)

        self.worker.submit(fn, done, fail, tr("Отправка в Telegram…") if push else tr("Сохранение версии…"))

    def _apply(self, snap: dict):
        # подпись содержимого: перерисовываем карточки, только если что-то изменилось
        snap["sig"] = hash((frozenset(snap["files"].items()), frozenset(snap["status"].items()),
                            frozenset(snap["versions"].items()), snap["head"]))
        self.snap = snap
        self.title.setText(snap["name"])
        files = snap["files"]
        top_dirs = {p.split("/", 1)[0] for p in files if "/" in p}
        text, color = STATE_TEXT[snap["state"]]
        parts = [files_word(len(files))] + ([folders_word(len(top_dirs))] if top_dirs else [])
        self.subtitle.setText("  ·  ".join(parts) + f"  ·  <span style='color:{color}'>{text}</span>")
        self.subtitle.setTextFormat(Qt.RichText)
        n = len(snap["changes"])
        self.btn_changes.setText(" " + (tr("Изменения ({n})", n=n) if n else tr("Изменения")))
        self.btn_changes.setStyleSheet(f"QToolButton {{ border-color: {theme.YELLOW}; }}" if n else "")
        self._update_changes_bar(snap)
        self.panel.update_from(snap)

        self.branch_box.blockSignals(True)
        self.branch_box.clear()
        local = sorted(snap["refs"]["heads"])
        if snap["branch"] and snap["branch"] not in local:
            local.append(snap["branch"])
        if not snap["branch"]:
            self.branch_box.addItem(tr("версия {id}", id=snap['head'][:8]), ("commit", snap["head"]))
        for b in local:
            self.branch_box.addItem(icon("branch", theme.MUTED, 16), b, ("local", b))
        for b in sorted(snap["refs"]["remote"]):
            if b not in snap["refs"]["heads"]:
                self.branch_box.addItem(icon("cloud", theme.MUTED, 16), b, ("remote", b))
        idx = self.branch_box.findData(("local", snap["branch"])) if snap["branch"] else 0
        self.branch_box.setCurrentIndex(max(idx, 0))
        self.branch_box.blockSignals(False)

        if self.versions.isVisible():
            self.versions.set_project(self.root, snap)
        self._render()
        self.project_changed.emit()

    # ---- отображение папки -----------------------------------------------------------------

    def set_filter(self, text: str):
        self.filter = text.strip().lower()
        self._render_key = None
        self._render()

    def _set_list_mode(self, on: bool):
        self.folders.set_list_mode(on)
        self.files.set_list_mode(on)

    def _set_card_size(self, key: str):
        if self.view_list.isChecked():  # размер значков — для сетки; переключаемся на неё
            self.view_grid.setChecked(True)
            self._set_list_mode(False)
        set_card_size(key)

    def _render(self):
        if not self.snap:
            return
        key = (self.snap["sig"], self.cwd, self.filter, self.sort_key, self.sort_desc, self.kind_filter,
               self.show_service)
        if key == self._render_key:
            return
        self._render_key = key
        files, status, versions = self._visible_files(), self.snap["status"], self.snap["versions"]
        root = Path(self.root)
        prefix = self.cwd + "/" if self.cwd else ""
        folder_counts: dict[str, int] = {}
        file_items = []
        show_ext = config.load_config().get("show_extensions", True)

        def file_item(rel, size, mtime):
            st = status.get(rel)
            v = versions.get(rel, 0)
            sub = human_size(size) + (f"  ·  v{v}" if v else "")
            if st == "M" and v:
                sub += " +"
            abs_path = str(root / rel)
            name = rel.rsplit("/", 1)[-1]
            label = name if show_ext or "." not in name.strip(".") else name.rsplit(".", 1)[0]
            return {"kind": "file", "title": name, "label": label, "rel": rel, "subtitle": sub,
                    "status": st, "abs_path": abs_path, "thumb_key": f"{abs_path}|{mtime}",
                    "tooltip": rel, "size": size, "mtime": mtime}

        if self.filter:
            for rel, (size, mtime) in sorted(files.items()):
                if self.filter in rel.lower():
                    file_items.append(file_item(rel, size, mtime))
        else:
            for rel, (size, mtime) in files.items():
                if not rel.startswith(prefix):
                    continue
                rest = rel[len(prefix):]
                if "/" in rest:
                    d = rest.split("/", 1)[0]
                    folder_counts[d] = folder_counts.get(d, 0) + 1
                else:
                    file_items.append(file_item(rel, size, mtime))
        total = len(file_items)
        file_items = self._sort_files([it for it in file_items if self._kind_ok(it)])
        shown = len(file_items)
        self._update_view_buttons(shown, total)
        if not self.filter and self.kind_filter == "all":
            file_items.append({"kind": "add", "title": ""})

        folder_items = []
        for d, c in sorted(folder_counts.items(), key=lambda x: x[0].lower()):
            st = folder_style.get(Path(self.root) / (prefix + d))
            folder_items.append({"kind": "folder", "title": d, "rel": prefix + d, "subtitle": files_word(c),
                                 "color": st.get("color") or theme.FOLDER_COLORS[0], "emblem": st.get("emblem"),
                                 "tooltip": prefix + d})
        self.folders.set_items(folder_items)
        self.files.set_items(file_items)
        if self.filter and not file_items:
            self.empty.setText(tr("Ничего не найдено по запросу «{query}»", query=self.filter))
            self.empty.show()
        elif self.kind_filter != "all" and not file_items:
            self.empty.setText(tr("В этой папке нет таких файлов ({kind}).",
                                  kind=tr(dict(self.FILTERS)[self.kind_filter]).lower()))
            self.empty.show()
        else:
            self.empty.hide()
        self._update_crumbs()
        self.location_changed.emit()

    def _update_crumbs(self):
        while self.crumbs.count():
            w = self.crumbs.takeAt(0).widget()
            if w:
                w.hide()
                w.deleteLater()
        parts = [("", self.snap["name"] if self.snap else "")]
        if self.filter:
            parts.append((None, tr("Результаты поиска")))
        else:
            acc = []
            for part in self.cwd.split("/") if self.cwd else []:
                acc.append(part)
                parts.append(("/".join(acc), part))
        self.path_icon.setPixmap(icon("folder", self.color or theme.TEXT, 16).pixmap(16, 16))
        for i, (rel, name) in enumerate(parts):
            last = i == len(parts) - 1
            b = QPushButton(name)
            b.setObjectName("pathSegLast" if last else "pathSeg")
            b.setProperty("noRipple", last)
            if rel is not None and not last:
                b.setCursor(Qt.PointingHandCursor)
                b.setToolTip(tr("Перейти в «{name}»", name=name))
                b.clicked.connect(lambda _=False, r=rel: self.navigate(r))
            self.crumbs.addWidget(b)
            subs = self._subdirs(rel) if rel is not None else []
            if subs and not (last and self.filter):
                self.crumbs.addWidget(self._chevron(rel, subs, parts[i + 1][0] if not last else None))
        can_up = bool(self.cwd) and not self.filter
        self.btn_up.setEnabled(can_up)
        self.btn_up.setToolTip(
            tr("Вверх: в папку «{name}» (Alt+↑)", name=parts[-2][1]) if can_up else
            tr("Результаты поиска") if self.filter else tr("Вы в корне проекта"))

    FILTERS = (("all", "Все файлы"), ("image", "Изображения"), ("video", "Видео"), ("audio", "Аудио"),
               ("doc", "Документы"), ("code", "Код"), ("archive", "Архивы"), ("changed", "Только изменённые"))
    SORTS = (("name", "По имени"), ("modified", "По дате изменения"), ("size", "По размеру"), ("type", "По типу"))

    def _build_view_menus(self):
        m = QMenu(self.btn_filter)
        g = QActionGroup(m)
        for key, text in self.FILTERS:
            if key == "changed":
                m.addSeparator()
            a = m.addAction(tr(text), lambda k=key: self._set_kind_filter(k))
            a.setCheckable(True)
            a.setChecked(key == self.kind_filter)
            a.setData(key)
            g.addAction(a)
        self.btn_filter.setMenu(m)
        m = QMenu(self.btn_sort)
        g = QActionGroup(m)
        for key, text in self.SORTS:
            a = m.addAction(tr(text), lambda k=key: self._set_sort(k, None))
            a.setCheckable(True)
            a.setChecked(key == self.sort_key)
            g.addAction(a)
        m.addSeparator()
        g2 = QActionGroup(m)
        for desc, text in ((False, "По возрастанию"), (True, "По убыванию")):
            a = m.addAction(tr(text), lambda d=desc: self._set_sort(None, d))
            a.setCheckable(True)
            a.setChecked(desc == self.sort_desc)
            g2.addAction(a)
        self.btn_sort.setMenu(m)
        self._update_view_buttons()

    def _update_view_buttons(self, shown: int | None = None, total: int | None = None):
        name = dict(self.FILTERS)[self.kind_filter]
        text = " " + tr(name)
        if self.kind_filter != "all" and shown is not None:
            text += f"  {shown}/{total}"
        self.btn_filter.setText(text)
        self.btn_filter.setProperty("active", self.kind_filter != "all")
        self.btn_filter.style().unpolish(self.btn_filter)
        self.btn_filter.style().polish(self.btn_filter)
        self.btn_sort.setText(" " + tr(dict(self.SORTS)[self.sort_key]) + (" ↓" if self.sort_desc else " ↑"))
        for b in (self.btn_filter, self.btn_sort):
            b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)

    def _visible_files(self) -> dict:
        """Файлы проекта для показа: без служебных, если «глазик» выключен (в версиях они всё равно есть)."""
        files = self.snap["files"] if self.snap else {}
        if self.show_service:
            return files
        return {rel: v for rel, v in files.items() if not is_service(rel)}

    def _update_service_button(self):
        on = self.show_service
        self.btn_service.setChecked(on)
        self.btn_service.setIcon(icon("eye" if on else "eye_off", theme.TEXT, 18))
        self.btn_service.setProperty("active", on)
        self.btn_service.style().unpolish(self.btn_service)
        self.btn_service.style().polish(self.btn_service)
        self.btn_service.setToolTip(
            tr("Служебные и скрытые файлы показаны (.tgvcignore, .gitignore, .env…). Нажмите, чтобы скрыть.")
            if on else
            tr("Служебные и скрытые файлы скрыты (.tgvcignore, .gitignore, .env…). Нажмите, чтобы показать. "
               "В версиях они сохраняются как обычно."))

    def _toggle_service(self):
        self.show_service = not self.show_service
        cfg = config.load_config()
        cfg["show_service_files"] = self.show_service
        config.save_config(cfg)
        telemetry.track("service_files", shown=self.show_service)
        self._update_service_button()
        if not self.show_service and self.cwd and any(is_service(p) for p in self.cwd.split("/")):
            self.cwd = ""  # открытая скрытая папка исчезла из вида — вернуться в корень
        self._render_key = None
        self._render()

    def _set_kind_filter(self, key: str):
        self.kind_filter = key
        telemetry.track("folder_filter", kind=key)
        self._render_key = None
        self._render()

    def _set_sort(self, key: str | None, desc: bool | None):
        if key is not None:
            if key == self.sort_key and desc is None:
                desc = not self.sort_desc  # повторный выбор — сменить направление
            self.sort_key = key
            if key in ("modified", "size") and desc is None and not self.sort_desc:
                desc = True  # новые и крупные — сверху
        if desc is not None:
            self.sort_desc = desc
        telemetry.track("folder_sort", key=self.sort_key, desc=self.sort_desc)
        cfg = config.load_config()
        cfg.update(folder_sort=self.sort_key, folder_sort_desc=self.sort_desc)
        config.save_config(cfg)
        self._build_view_menus()
        self._render_key = None
        self._render()

    def _sort_files(self, items: list[dict]) -> list[dict]:
        k = self.sort_key
        if k == "modified":
            key = lambda x: (x["mtime"], x["title"].lower())
        elif k == "size":
            key = lambda x: (x["size"], x["title"].lower())
        elif k == "type":
            key = lambda x: (kind_of(x["title"]), x["title"].rsplit(".", 1)[-1].lower() if "." in x["title"] else "",
                             x["title"].lower())
        else:
            key = lambda x: x["title"].lower()
        return sorted(items, key=key, reverse=self.sort_desc)

    def _kind_ok(self, it: dict) -> bool:
        f = self.kind_filter
        if f == "all":
            return True
        if f == "changed":
            return it.get("status") in ("A", "M")
        return kind_of(it["title"]) == f

    def _subdirs(self, rel: str) -> list[str]:
        """Подпапки папки rel (по списку файлов проекта)."""
        if not self.snap:
            return []
        prefix = rel + "/" if rel else ""
        out = set()
        for f in self._visible_files():
            if f.startswith(prefix):
                rest = f[len(prefix):]
                if "/" in rest:
                    out.add(rest.split("/", 1)[0])
        return sorted(out, key=str.lower)

    def _chevron(self, rel: str, subs: list[str], current: str | None) -> QToolButton:
        """› после папки: меню её подпапок, чтобы перейти в соседнюю за один клик."""
        b = QToolButton()
        b.setObjectName("pathChevron")
        b.setIcon(icon("chevron", theme.MUTED, 14))
        b.setIconSize(QSize(14, 14))
        b.setCursor(Qt.PointingHandCursor)
        b.setToolTip(tr("Папки внутри"))
        b.setPopupMode(QToolButton.InstantPopup)
        m = QMenu(b)
        prefix = rel + "/" if rel else ""
        for name in subs:
            a = m.addAction(icon("folder", self.color or theme.TEXT, 16), name,
                            lambda r=prefix + name: self.navigate(r))
            if prefix + name == current:
                f = a.font()
                f.setBold(True)
                a.setFont(f)
        b.setMenu(m)
        return b

    def go_up(self):
        if self.filter:
            return
        if self.cwd:
            self.navigate(self.cwd.rsplit("/", 1)[0] if "/" in self.cwd else "")

    def navigate(self, rel: str, record: bool = True):
        if record and rel != self.cwd:
            self.back_stack.append(self.cwd)
            self.fwd_stack.clear()
        self.cwd = rel
        self._render_key = None
        self._render()
        self.scroll.verticalScrollBar().setValue(0)

    def go_back(self):
        if self.back_stack:
            self.fwd_stack.append(self.cwd)
            self.navigate(self.back_stack.pop(), record=False)

    def go_forward(self):
        if self.fwd_stack:
            self.back_stack.append(self.cwd)
            self.navigate(self.fwd_stack.pop(), record=False)

    # ---- действия с элементами ------------------------------------------------------------

    def _activated(self, index):
        it = index.data(Qt.UserRole + 1)
        if it["kind"] == "folder":
            self.navigate(it["rel"])
        elif it["kind"] == "file":
            os.startfile(it["abs_path"])

    def _context_menu(self, view, pos):
        idx = view.indexAt(pos)
        if idx.isValid():
            self._item_menu(idx, view.viewport().mapToGlobal(pos))

    def _item_menu(self, index, gpos):
        it = index.data(Qt.UserRole + 1)
        if it["kind"] not in ("file", "folder"):
            return
        path = Path(self.root) / it["rel"]
        m = QMenu(self)
        if it["kind"] == "folder":
            m.addAction(tr("Открыть"), lambda: self.navigate(it["rel"]))
            m.addAction(tr("Показать в проводнике"), lambda: os.startfile(str(path)))
            m.addSeparator()
            folder_style.add_menus(m, self, it.get("color"), it.get("emblem"),
                                   lambda c: self._style_folder(path, color=c),
                                   lambda e: self._style_folder(path, emblem=e))
        else:
            m.addAction(tr("Открыть"), lambda: os.startfile(str(path)))
            m.addAction(tr("Показать в проводнике"),
                        lambda: subprocess.Popen(["explorer", "/select,", str(path)]))
            m.addAction(tr("Версии файла…"), lambda: self._file_history(it["rel"]))
        m.addSeparator()
        m.addAction(tr("Переименовать…"), lambda: self._rename(it))
        m.addAction(tr("Удалить"), lambda: self._delete(it))
        m.exec(gpos)

    def _style_folder(self, path: Path, **values):
        folder_style.update(path, **values)
        self._render_key = None
        self._render()

    def update_header_icon(self):
        """Папка проекта в заголовке — с его цветом и значком."""
        if self.root:
            self.folder_icon.setPixmap(folder_pixmap(self.color, emblem=folder_style.emblem(self.root)))

    def _file_history(self, rel: str):
        dlg = FileHistoryDialog(self.root, rel, self, worker=self.worker)
        dlg.restored.connect(self._done)
        dlg.exec()
        self.refresh()

    def _rename(self, it):
        old = Path(self.root) / it["rel"]
        name, ok = dialogs.get_text(self, tr("Переименовать"), tr("Новое имя:"), text=old.name)
        if ok and name.strip() and name.strip() != old.name:
            new = old.with_name(name.strip())
            if new.exists():
                dialogs.warning(self, tr("Переименовать"), tr("Файл или папка с таким именем уже есть."))
                return
            old.rename(new)
            folder_style.move(old, new)
            self.refresh()

    def _delete(self, it):
        path = Path(self.root) / it["rel"]
        text = (tr("Переместить папку «{name}» в корзину?", name=path.name) if it["kind"] == "folder"
                else tr("Переместить файл «{name}» в корзину?", name=path.name))
        r = dialogs.question(self, tr("Удалить"), text + "\n\n" + tr("Сохранённые версии останутся в истории проекта."))
        if r == QMessageBox.Yes:
            if not QFile.moveToTrash(str(path)):
                dialogs.warning(self, tr("Удалить"), tr("Не удалось переместить в корзину."))
            self.refresh()

    def new_folder(self):
        name, ok = dialogs.get_text(self, tr("Новая папка"), tr("Имя папки:"))
        if ok and name.strip():
            (Path(self.root) / self.cwd / name.strip()).mkdir(parents=True, exist_ok=True)
            dialogs.information(self, tr("Новая папка"),
                                tr("Папка создана. Пустые папки не хранятся в версиях — загрузите в неё файлы."))
            self.navigate((self.cwd + "/" if self.cwd else "") + name.strip())

    # ---- загрузка файлов --------------------------------------------------------------------

    # перетаскивание файлов в окно обрабатывает MainWindow (DropFilter) и вызывает upload()

    def drop_target(self) -> str:
        """Куда попадут перетащенные файлы: «Проект / папка»."""
        name = self.snap["name"] if self.snap else Path(self.root).name
        return " / ".join([name] + (self.cwd.split("/") if self.cwd else []))

    def upload_files(self):
        if not self.root:
            return
        paths, _ = QFileDialog.getOpenFileNames(self, tr("Выберите файлы для загрузки"))
        if paths:
            self.upload(paths)

    def upload_folder(self):
        d = QFileDialog.getExistingDirectory(self, tr("Выберите папку для загрузки"))
        if d:
            self.upload([d])

    def upload(self, paths: list[str]):
        dest = Path(self.root) / self.cwd
        root_res = Path(self.root).resolve()
        if any(Path(p).resolve() == root_res or root_res in Path(p).resolve().parents for p in paths):
            dialogs.warning(self, tr("Загрузка"), tr("Эти файлы уже находятся в папке проекта."))
            return
        exists = [Path(p).name for p in paths if (dest / Path(p).name).exists()]
        if exists:
            r = dialogs.question(self, tr("Файлы уже есть"),
                                 tr("Заменить новыми версиями?") + "\n\n" + "\n".join("• " + n for n in exists[:15])
                                 + "\n\n" + tr("Прежние версии останутся в истории."))
            if r != QMessageBox.Yes:
                return
        root, push = self.root, auto_push()
        names = [Path(p).name for p in paths]

        def fn():
            dest.mkdir(parents=True, exist_ok=True)
            for p in paths:
                src = Path(p)
                if src.is_dir():
                    shutil.copytree(src, dest / src.name, dirs_exist_ok=True)
                else:
                    shutil.copy2(src, dest / src.name)
            repo = Repo(Path(root))
            label = ", ".join(names[:3]) + (tr(" и ещё {n}", n=len(names) - 3) if len(names) > 3 else "")
            cid = repo.commit(tr("Загружено: {files}", files=label))
            if cid and push and repo.branch:
                r, c = self.worker.remote_and_key()
                sync.push(repo, r, c, log=lambda *_: None)
                return tr("Загружено и отправлено в Telegram: {files}", files=label)
            return tr("Загружено: {files}", files=label) if cid else tr("Файлы не изменились")

        self.worker.submit(fn, self._done, self._error, tr("Загрузка файлов…"))

    # ---- версии, ветки, синхронизация ------------------------------------------------------

    def open_versions(self, tab: int):
        if not self.snap:
            return
        self.versions.set_project(self.root, self.snap)
        self.versions.tabs.setCurrentIndex(tab)
        self.versions.show()
        self.versions.raise_()
        self.versions.activateWindow()

    def _done(self, text: str):
        if text:
            self.message.emit(tr_msg(text))
        self.refresh()

    def _error(self, e):
        if isinstance(e, sync.PushCancelled):  # остановили сами — не ошибка
            telemetry.track("upload_stopped")
            self._done(str(e))
            return
        if isinstance(e, DirtyWorktree) and self.snap and self.snap.get("changes") and self.snap.get("branch"):
            # в Telegram новые версии, а в папке несохранённые правки — предложить сохранить и повторить
            self.refresh()
            r = dialogs.question(
                self, tr("Синхронизация"),
                tr("В Telegram есть новые версии, а в папке — несохранённые изменения ({n}). Сохранить их как "
                   "версию и затем синхронизировать?", n=len(self.snap["changes"])) + "\n\n"
                + tr("Если одни и те же места изменены и здесь, и на другом компьютере, T-Hub покажет конфликты."),
                QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Yes)
            if r == QMessageBox.Yes:
                self.panel.commit(then=lambda: self._remote_op(self._dirty_retry))
            return
        telemetry.error(e, "browser")
        dialogs.warning(self, tr("Ошибка"), friendly_error(e))
        self.refresh()

    def _report_merge(self, res):
        msg, conflicts = res
        if conflicts:
            dialogs.warning(
                self, tr("Конфликты"),
                tr("Одни и те же места изменены в обеих версиях:") + "\n\n"
                + "\n".join("• " + c for c in conflicts[:30]) + "\n\n"
                + tr("Откройте эти файлы, оставьте нужный вариант между маркерами "
                     "<<<<<<< ======= >>>>>>> и сохраните версию."))
            self.open_versions(0)
        self._done(msg)

    def _remote_op(self, op: str):
        """push — отправить; pull — скачать; sync — проверить Telegram и спросить, скачивать ли новые версии
        (свои сохранённые версии отправляются); sync_pull — скачать и отправить (после согласия)."""
        if not self.root or self.btn_sync.busy():
            return
        root = self.root
        self._dirty_retry = "sync_pull" if op in ("sync", "sync_pull") else op

        def fn():
            repo = Repo(Path(root))
            r, c = self.worker.remote_and_key()
            quiet = lambda *_: None
            if op == "push":
                return tr_msg(sync.push(repo, r, c, log=quiet)), []
            if op == "sync":
                # только проверка: описания версий, файлы в папке не меняются
                if repo.cfg.get("head_msg") and repo.branch:
                    sync.fetch(repo, r, c, log=quiet)
                    repo = Repo(Path(root))
                    tip = repo.refs["remote"].get(repo.branch)
                    incoming, _out = incoming_outgoing(repo, repo.head(), tip)
                    if incoming:
                        return {"ask": incoming}
                if repo.head() and repo.branch and repo.sync_state() in ("local", "ahead"):
                    return tr_msg(sync.push(repo, r, c, log=quiet)), []
                return tr("Новых версий в Telegram нет."), []
            res = ("", [])
            if repo.cfg.get("head_msg"):
                res = sync.pull(repo, r, c, log=quiet)
                res = (tr_msg(res[0]), res[1])
                if res[1] or op == "pull":
                    return res
            repo = Repo(Path(root))
            if repo.head() and repo.branch:
                return (res[0] + " " if res[0] else "") + tr_msg(sync.push(repo, r, c, log=quiet)), []
            return res

        labels = {"push": tr("Отправка в Telegram…"), "pull": tr("Получение из Telegram…"),
                  "sync": tr("Проверка Telegram…"), "sync_pull": tr("Синхронизация с Telegram…")}
        self.btn_sync.start()

        def ok(res):
            self.btn_sync.finish()
            if isinstance(res, dict):  # в Telegram новые версии — не скачивать самим, показать в панели
                self.panel._checked_at[root] = time.time()
                self.refresh()
                n = len(res["ask"])
                self._done(tr("В Telegram новые версии: {n} — чтобы забрать их, нажмите «Скачать изменения» "
                              "в панели справа.", n=plural(n, "версия|версии|версий")))
                if not self.panel.isVisible():
                    self._toggle_panel()
                return
            n = len((self.snap or {}).get("changes", []))
            if n and op != "push" and not res[1]:  # синхронизация не трогает несохранённое — подсказать
                res = ((res[0] + "  ·  " if res[0] else "")
                       + tr("Несохранённых изменений: {n} — сохраните версию, чтобы отправить их.", n=n), res[1])
            self._report_merge(res)

        def err(e):
            self.btn_sync.finish()
            self._error(e)
        self.worker.submit(fn, ok, err, labels[op])

    def _checkout(self, target: str):
        force = False
        if self.snap and self.snap["changes"]:
            r = dialogs.question(self, tr("Несохранённые изменения"),
                                 tr("Есть несохранённые изменения. Отбросить их и переключиться?") + "\n\n"
                                 + tr("Чтобы не потерять их, нажмите «Отмена» и сначала сохраните версию."),
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if r != QMessageBox.Yes:
                self.refresh()
                return
            force = True
        root = self.root
        self.worker.submit(lambda: Repo(Path(root)).checkout(target, force=force), self._done, self._error,
                           tr("Переключение…"))

    def _branch_selected(self, index: int):
        kind, name = self.branch_box.itemData(index)
        if kind == "commit" or (kind == "local" and name == (self.snap or {}).get("branch")):
            return
        self._checkout(name)

    def _new_branch(self):
        name, ok = dialogs.get_text(self, tr("Новая ветка"), tr("Имя новой ветки (от текущего состояния):"))
        if ok and name.strip():
            root, name = self.root, name.strip()
            self.worker.submit(lambda: Repo(Path(root)).checkout(name, create=True), self._done, self._error,
                               tr("Создание ветки…"))

    def _merge_branch(self):
        if not self.snap:
            return
        cur = self.snap["branch"]
        names = [n for n in sorted(set(self.snap["refs"]["heads"]) | set(self.snap["refs"]["remote"])) if n != cur]
        if not names:
            dialogs.information(self, tr("Слияние"), tr("Других веток нет."))
            return
        name, ok = dialogs.get_item(self, tr("Слияние"), tr("Слить в «{branch}» ветку:", branch=cur), names, 0, False)
        if ok:
            root = self.root

            def fn():
                repo = Repo(Path(root))
                return repo.merge(repo.resolve(name), name)

            self.worker.submit(fn, self._report_merge, self._error, tr("Слияние…"))

    def _delete_branch(self):
        if not self.snap:
            return
        names = [n for n in sorted(self.snap["refs"]["heads"]) if n != self.snap["branch"]]
        if not names:
            dialogs.information(self, tr("Удаление ветки"), tr("Нет веток для удаления (текущую удалить нельзя)."))
            return
        name, ok = dialogs.get_item(self, tr("Удаление ветки"), tr("Удалить локальную ветку:"), names, 0, False)
        if ok:
            root = self.root
            self.worker.submit(lambda: (Repo(Path(root)).delete_branch(name), tr("Ветка {name} удалена", name=name))[1],
                               self._done, self._error)
