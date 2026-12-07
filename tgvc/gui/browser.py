"""Файловый браузер проекта: шапка, навигация по папкам, карточки, загрузка, версии."""

import os
import shutil
import subprocess
from pathlib import Path

from PySide6.QtCore import QFile, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QKeySequence, QPainter, QPixmap, QShortcut
from PySide6.QtWidgets import (QApplication, QButtonGroup, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel,
                               QMenu, QMessageBox, QPushButton, QScrollArea, QToolButton, QVBoxLayout,
                               QWidget)

from .. import config, sync
from ..i18n import plural, tr, tr_msg
from ..repo import Repo
from . import dialogs, theme
from .cards import CardView
from .common import friendly_error, human_size
from .painting import icon, paint_folder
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


def folder_pixmap(color: str, w: int = 52, h: int = 44) -> QPixmap:
    pm = QPixmap(w * 2, h * 2)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    paint_folder(p, QRectF(1, 1, w - 2, h - 2), color)
    p.end()
    return pm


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
    return {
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
    remove_requested = Signal(str)
    project_changed = Signal()

    def __init__(self, worker, parent=None):
        super().__init__(parent)
        self.worker = worker
        self.root: str | None = None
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
        self.btn_changes = self._tool("changes", tr("Изменения"), lambda: self.open_versions(0))
        self.btn_changes.setToolTip(tr("Несохранённые изменения и сохранение версии"))
        head.addWidget(self.btn_changes)
        self.btn_history = self._tool("history", "", lambda: self.open_versions(1))
        self.btn_history.setToolTip(tr("История версий проекта"))
        head.addWidget(self.btn_history)
        self.btn_sync = self._tool("sync", tr("Синхронизировать"), lambda: self._remote_op("sync"))
        self.btn_sync.setToolTip(tr("Получить новые версии из Telegram и отправить свои"))
        head.addWidget(self.btn_sync)

        self.view_grid = self._tool("grid", "", None, checkable=True)
        self.view_list = self._tool("list", "", None, checkable=True)
        self.view_grid.setChecked(True)
        grp = QButtonGroup(self)
        grp.addButton(self.view_grid)
        grp.addButton(self.view_list)
        grp.buttonClicked.connect(lambda b: self._set_list_mode(b is self.view_list))
        seg = QHBoxLayout()
        seg.setSpacing(2)
        seg.addWidget(self.view_grid)
        seg.addWidget(self.view_list)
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
        # «Назад» / «Вперёд» по папкам проекта (как в проводнике); видны, когда есть куда вернуться
        self.btn_back = self._tool("back", "", self.go_back)
        self.btn_fwd = self._tool("forward", "", self.go_forward)
        for b, tip in ((self.btn_back, tr("Назад к предыдущей папке (Alt+←)")),
                       (self.btn_fwd, tr("Вперёд (Alt+→)"))):
            b.setObjectName("navArrow")
            b.setToolTip(tip)
        QShortcut(QKeySequence("Alt+Left"), self, self.go_back)
        QShortcut(QKeySequence("Alt+Right"), self, self.go_forward)
        nav.addWidget(self.btn_back)
        nav.addWidget(self.btn_fwd)
        nav.addSpacing(8)
        self.crumbs = QHBoxLayout()
        self.crumbs.setSpacing(2)
        nav.addLayout(self.crumbs)
        nav.addStretch(1)
        lay.addLayout(nav)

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
        lay.addWidget(self.scroll, 1)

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
        self.snap = None
        self.cwd = ""
        self.back_stack.clear()
        self.fwd_stack.clear()
        self._render_key = None
        self.folder_icon.setPixmap(folder_pixmap(color))
        self.title.setText(Path(root).name)
        self.subtitle.setText(tr("загрузка…"))
        self.folders.set_items([])
        self.files.set_items([])
        self.refresh(label=tr("Загрузка проекта…"))

    def refresh_view(self):
        """Перерисовать карточки (например, после смены настройки показа расширений)."""
        self._render_key = None
        self._render()

    def refresh(self, label: str = ""):
        if not self.root or self._refreshing:
            return
        self._refreshing = True
        root = self.root

        def ok(snap):
            self._refreshing = False
            if root == self.root:
                self._apply(snap)

        def err(e):
            self._refreshing = False
            if label:
                self._error(e)

        self.worker.submit(lambda: browse_snapshot(root), ok, err, label)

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
        self.changes_bar.setVisible(show)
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

    def _render(self):
        if not self.snap:
            return
        key = (self.snap["sig"], self.cwd, self.filter)
        if key == self._render_key:
            return
        self._render_key = key
        files, status, versions = self.snap["files"], self.snap["status"], self.snap["versions"]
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
                    "tooltip": rel}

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
            file_items.sort(key=lambda x: x["title"].lower())
            file_items.append({"kind": "add", "title": ""})

        folder_items = [{"kind": "folder", "title": d, "rel": prefix + d, "subtitle": files_word(c),
                         "color": theme.FOLDER_COLORS[0], "tooltip": prefix + d}
                        for d, c in sorted(folder_counts.items(), key=lambda x: x[0].lower())]
        self.folders.set_items(folder_items)
        self.files.set_items(file_items)
        if self.filter and not file_items:
            self.empty.setText(tr("Ничего не найдено по запросу «{query}»", query=self.filter))
            self.empty.show()
        else:
            self.empty.hide()
        self._update_crumbs()

    def _update_crumbs(self):
        while self.crumbs.count():
            w = self.crumbs.takeAt(0).widget()
            if w:
                w.deleteLater()
        parts = [("", self.snap["name"] if self.snap else "")]
        if self.filter:
            parts.append((None, tr("Результаты поиска")))
        else:
            acc = []
            for part in self.cwd.split("/") if self.cwd else []:
                acc.append(part)
                parts.append(("/".join(acc), part))
        for i, (rel, name) in enumerate(parts):
            if i:
                sep = QLabel("›")
                sep.setObjectName("muted")
                self.crumbs.addWidget(sep)
            b = QPushButton(name)
            b.setObjectName("flat")
            last = i == len(parts) - 1
            b.setStyleSheet("font-weight: 600;" if last else f"color: {theme.MUTED};")
            if rel is not None and not last:
                b.clicked.connect(lambda _=False, r=rel: self.navigate(r))
            self.crumbs.addWidget(b)
        self.btn_back.setEnabled(bool(self.back_stack))
        self.btn_fwd.setEnabled(bool(self.fwd_stack))
        show = bool(self.back_stack or self.fwd_stack)  # в начале — без «пустых» стрелок
        self.btn_back.setVisible(show)
        self.btn_fwd.setVisible(show)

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
        else:
            m.addAction(tr("Открыть"), lambda: os.startfile(str(path)))
            m.addAction(tr("Показать в проводнике"),
                        lambda: subprocess.Popen(["explorer", "/select,", str(path)]))
            m.addAction(tr("Версии файла…"), lambda: self._file_history(it["rel"]))
        m.addSeparator()
        m.addAction(tr("Переименовать…"), lambda: self._rename(it))
        m.addAction(tr("Удалить"), lambda: self._delete(it))
        m.exec(gpos)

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
            self._done(str(e))
            return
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
        if not self.root:
            return
        root = self.root

        def fn():
            repo = Repo(Path(root))
            r, c = self.worker.remote_and_key()
            quiet = lambda *_: None
            if op == "push":
                return tr_msg(sync.push(repo, r, c, log=quiet)), []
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
                  "sync": tr("Синхронизация с Telegram…")}
        self.worker.submit(fn, self._report_merge, self._error, labels[op])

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
