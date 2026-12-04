"""Страница проекта: изменения, история, файлы, ветки и синхронизация."""

import os
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileIconProvider,
                               QHBoxLayout, QHeaderView, QInputDialog, QLabel, QListWidget,
                               QListWidgetItem, QMenu, QMessageBox, QPlainTextEdit, QPushButton,
                               QSplitter, QTabWidget, QToolButton, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from .. import sync
from ..objects import LARGE
from ..repo import Repo
from .common import MAX_DIFF_BYTES, DiffView, friendly_error, human_size, human_time, make_diff

STATE_TEXT = {
    "empty": ("Коммитов пока нет", None),
    "local": ("Ветка ещё не отправлена в Telegram", "#d29922"),
    "synced": ("Синхронизировано с Telegram", "#3fb950"),
    "ahead": ("Есть неотправленные коммиты", "#d29922"),
    "behind": ("В Telegram есть новые изменения", "#58a6ff"),
    "diverged": ("Ветка разошлась с Telegram — синхронизируйте", "#e5534b"),
    "detached": ("Просмотр старой версии (вне ветки)", "#a371f7"),
}
CHANGE_MARK = {"A": ("+", "#3fb950", "добавлен"), "M": ("~", "#d29922", "изменён"),
               "D": ("−", "#e5534b", "удалён")}


def _snapshot(root: str) -> dict:
    """Выполняется в фоновом потоке: состояние проекта для отображения."""
    repo = Repo(Path(root))
    st = repo.status()
    return {
        "name": repo.cfg["name"], "project_id": repo.cfg["project_id"],
        "branch": repo.branch, "head": repo.head(), "refs": repo.refs,
        "merge_head": repo.cfg.get("merge_head"), "pushed": bool(repo.cfg.get("head_msg")),
        "state": repo.sync_state(),
        "changes": [("A", p) for p in st.added] + [("M", p) for p in st.modified] + [("D", p) for p in st.deleted],
    }


class ProjectPage(QWidget):
    opened_other = Signal(str)  # путь к проекту (после клонирования и т.п.)

    def __init__(self, worker, parent=None):
        super().__init__(parent)
        self.worker = worker
        self.root: str | None = None
        self.snap: dict | None = None
        self._last_head = object()
        self._refreshing = False
        self._icons = QFileIconProvider()

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 8)
        lay.setSpacing(8)

        # ---- шапка -------------------------------------------------------------
        head = QHBoxLayout()
        self.title = QLabel()
        f = self.title.font()
        f.setPointSize(15)
        f.setBold(True)
        self.title.setFont(f)
        head.addWidget(self.title)
        head.addSpacing(12)
        head.addWidget(QLabel("Ветка:"))
        self.branch_box = QComboBox()
        self.branch_box.setMinimumWidth(170)
        self.branch_box.activated.connect(self._branch_selected)
        head.addWidget(self.branch_box)
        self.branch_menu_btn = QToolButton()
        self.branch_menu_btn.setText("Ветки ▾")
        self.branch_menu_btn.setPopupMode(QToolButton.InstantPopup)
        m = QMenu(self)
        m.addAction("Новая ветка…", self._new_branch)
        m.addAction("Слить ветку в текущую…", self._merge_branch)
        m.addSeparator()
        m.addAction("Удалить ветку…", self._delete_branch)
        self.branch_menu_btn.setMenu(m)
        head.addWidget(self.branch_menu_btn)
        head.addStretch(1)
        self.btn_pull = QPushButton("↓ Получить")
        self.btn_push = QPushButton("↑ Отправить")
        self.btn_sync = QPushButton("⟳ Синхронизировать")
        self.btn_sync.setDefault(True)
        self.btn_pull.setToolTip("Скачать изменения из Telegram и слить с текущей веткой")
        self.btn_push.setToolTip("Отправить коммиты текущей ветки в «Избранное»")
        self.btn_sync.setToolTip("Получить, а затем отправить изменения")
        self.btn_pull.clicked.connect(lambda: self._remote_op("pull"))
        self.btn_push.clicked.connect(lambda: self._remote_op("push"))
        self.btn_sync.clicked.connect(lambda: self._remote_op("sync"))
        for b in (self.btn_pull, self.btn_push, self.btn_sync):
            b.setMinimumHeight(30)
            head.addWidget(b)
        lay.addLayout(head)

        self.state_label = QLabel()
        lay.addWidget(self.state_label)
        self.merge_banner = QLabel("Идёт слияние с конфликтами. Исправьте отмеченные файлы "
                                   "(маркеры <<<<<<< ======= >>>>>>>) и нажмите «Зафиксировать».")
        self.merge_banner.setWordWrap(True)
        self.merge_banner.setStyleSheet("background: rgba(255,170,0,0.18); padding: 8px; border-radius: 6px;")
        self.merge_banner.hide()
        lay.addWidget(self.merge_banner)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        lay.addWidget(self.tabs, 1)
        self.tabs.addTab(self._build_changes(), "Изменения")
        self.tabs.addTab(self._build_history(), "История")
        self.tabs.addTab(self._build_files(), "Файлы")

        self.timer = QTimer(self)
        self.timer.setInterval(2500)
        self.timer.timeout.connect(self._auto_refresh)
        self.timer.start()

    # ---- вкладка «Изменения» -----------------------------------------------------

    def _build_changes(self) -> QWidget:
        split = QSplitter(Qt.Horizontal)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 8, 0, 0)
        self.changes_title = QLabel("Изменения")
        ll.addWidget(self.changes_title)
        self.changes = QListWidget()
        self.changes.setUniformItemSizes(True)
        self.changes.currentItemChanged.connect(self._show_change_diff)
        self.changes.itemDoubleClicked.connect(lambda it: self._open_path(it.data(Qt.UserRole)[1]))
        ll.addWidget(self.changes, 1)
        self.commit_msg = QPlainTextEdit()
        self.commit_msg.setPlaceholderText("Описание изменений (Ctrl+Enter — зафиксировать)")
        self.commit_msg.setFixedHeight(76)
        ll.addWidget(self.commit_msg)
        row = QHBoxLayout()
        self.push_after = QCheckBox("Сразу отправить в Telegram")
        self.push_after.setChecked(True)
        row.addWidget(self.push_after)
        row.addStretch(1)
        self.btn_commit = QPushButton("Зафиксировать")
        self.btn_commit.setMinimumHeight(30)
        self.btn_commit.clicked.connect(self._commit)
        row.addWidget(self.btn_commit)
        ll.addLayout(row)
        QShortcut(QKeySequence("Ctrl+Return"), self.commit_msg, activated=self._commit)
        split.addWidget(left)
        self.change_diff = DiffView()
        split.addWidget(self.change_diff)
        split.setSizes([340, 700])
        return split

    def _show_change_diff(self, item, _prev=None):
        if not item or not self.root:
            self.change_diff.clear()
            return
        kind, path = item.data(Qt.UserRole)
        repo = Repo(Path(self.root))
        flat = repo.head_flat()
        fp = Path(self.root) / path
        old_size = flat[path][1] if path in flat else 0
        new_size = fp.stat().st_size if fp.exists() else 0
        if max(old_size, new_size) > MAX_DIFF_BYTES:
            self.change_diff.setPlainText(
                f"Файл слишком большой для просмотра: {human_size(old_size)} → {human_size(new_size)}")
            return
        before = repo.store.read_file_bytes(flat[path][0]) if path in flat else None
        after = fp.read_bytes() if fp.exists() else None
        self.change_diff.setPlainText(make_diff(before, after, path))

    def _commit(self):
        if not self.snap:
            return
        msg = self.commit_msg.toPlainText().strip()
        if not self.snap["changes"] and not self.snap["merge_head"]:
            QMessageBox.information(self, "Нечего фиксировать", "Изменений нет.")
            return
        if not msg:
            self.commit_msg.setFocus()
            self.commit_msg.setPlaceholderText("Сначала опишите изменения")
            return
        root, push = self.root, self.push_after.isChecked()

        def fn():
            repo = Repo(Path(root))
            cid = repo.commit(msg)
            if cid and push and repo.branch:
                r, c = self.worker.remote_and_key()
                return f"Зафиксировано {cid[:10]}. " + sync.push(repo, r, c)
            return f"Зафиксировано {cid[:10]}" if cid else "Изменений нет"

        def ok(text):
            self.commit_msg.clear()
            self._done(text)

        self.worker.submit(fn, ok, self._error, "Фиксация изменений…")

    # ---- вкладка «История» ------------------------------------------------------

    def _build_history(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        row = QHBoxLayout()
        self.btn_open_ver = QPushButton("Открыть эту версию")
        self.btn_open_ver.clicked.connect(self._checkout_commit)
        self.btn_branch_here = QPushButton("Новая ветка отсюда…")
        self.btn_branch_here.clicked.connect(self._branch_from_commit)
        row.addWidget(self.btn_open_ver)
        row.addWidget(self.btn_branch_here)
        row.addStretch(1)
        lay.addLayout(row)
        vsplit = QSplitter(Qt.Vertical)
        self.history = QTreeWidget()
        self.history.setHeaderLabels(["Описание", "Автор", "Дата", "Коммит"])
        self.history.setRootIsDecorated(False)
        self.history.setUniformRowHeights(True)
        self.history.setAlternatingRowColors(True)
        self.history.header().setSectionResizeMode(0, QHeaderView.Stretch)
        for i in (1, 2, 3):
            self.history.header().setSectionResizeMode(i, QHeaderView.ResizeToContents)
        self.history.currentItemChanged.connect(self._show_commit)
        vsplit.addWidget(self.history)
        hsplit = QSplitter(Qt.Horizontal)
        self.commit_files = QListWidget()
        self.commit_files.currentItemChanged.connect(self._show_commit_file)
        hsplit.addWidget(self.commit_files)
        self.commit_diff = DiffView()
        self.commit_diff.setPlaceholderText("Выберите коммит и файл")
        hsplit.addWidget(self.commit_diff)
        hsplit.setSizes([300, 700])
        vsplit.addWidget(hsplit)
        vsplit.setSizes([300, 320])
        lay.addWidget(vsplit, 1)
        return w

    def _reload_history(self, repo: Repo):
        marks: dict[str, list[str]] = {}
        for b, c in repo.refs["heads"].items():
            marks.setdefault(c, []).append(b)
        for b, c in repo.refs["remote"].items():
            marks.setdefault(c, []).append(f"☁ {b}")
        self.history.clear()
        items = []
        head = repo.head()
        for cid, c in repo.log(limit=1000):
            msg = (c["message"] or "").splitlines()[0] if c["message"] else ""
            tags = marks.get(cid)
            text = (f"[{', '.join(tags)}]  " if tags else "") + msg
            it = QTreeWidgetItem([text, c["author"], human_time(c["time"]), cid[:10]])
            it.setData(0, Qt.UserRole, cid)
            if cid == head:
                f = it.font(0)
                f.setBold(True)
                it.setFont(0, f)
            if len(c["parents"]) > 1:
                it.setForeground(0, QColor("#a371f7"))
            items.append(it)
        self.history.addTopLevelItems(items)
        self.commit_files.clear()
        self.commit_diff.clear()

    def _show_commit(self, item, _prev=None):
        self.commit_files.clear()
        self.commit_diff.clear()
        if not item:
            return
        repo = Repo(Path(self.root))
        cid = item.data(0, Qt.UserRole)
        c = repo.read_commit(cid)
        self.commit_diff.setPlainText(
            f"Коммит {cid}\nАвтор: {c['author']}\nДата: {human_time(c['time'])}\n\n{c['message']}")
        for kind, path, old, new in repo.commit_changes(cid):
            mark, color, word = CHANGE_MARK[kind]
            li = QListWidgetItem(f"{mark}  {path}")
            li.setForeground(QColor(color))
            li.setToolTip(f"Файл {word}")
            li.setData(Qt.UserRole, (path, old, new))
            self.commit_files.addItem(li)

    def _show_commit_file(self, item, _prev=None):
        if not item:
            return
        path, old, new = item.data(Qt.UserRole)
        repo = Repo(Path(self.root))
        if any(o and repo.store.get(o)[0] == LARGE for o in (old, new)):
            self.commit_diff.setPlainText("Файл слишком большой для просмотра.")
            return
        rd = lambda oid: repo.store.read_file_bytes(oid) if oid else None
        self.commit_diff.setPlainText(make_diff(rd(old), rd(new), path))

    def _selected_commit(self) -> str | None:
        it = self.history.currentItem()
        if not it:
            QMessageBox.information(self, "История", "Выберите коммит в списке.")
            return None
        return it.data(0, Qt.UserRole)

    def _checkout_commit(self):
        cid = self._selected_commit()
        if cid:
            self._checkout(cid)

    def _branch_from_commit(self):
        cid = self._selected_commit()
        if not cid:
            return
        name, ok = QInputDialog.getText(self, "Новая ветка", f"Имя ветки (от коммита {cid[:10]}):")
        if ok and name.strip():
            name = name.strip()
            root = self.root

            def fn():
                repo = Repo(Path(root))
                repo.create_branch(name, cid)
                return repo.checkout(name)

            self.worker.submit(fn, self._done, self._error, "Создание ветки…")

    # ---- вкладка «Файлы» --------------------------------------------------------

    def _build_files(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        row = QHBoxLayout()
        b = QPushButton("Открыть папку проекта")
        b.clicked.connect(lambda: os.startfile(self.root) if self.root else None)
        row.addWidget(b)
        self.files_info = QLabel()
        row.addWidget(self.files_info)
        row.addStretch(1)
        lay.addLayout(row)
        self.files = QTreeWidget()
        self.files.setHeaderLabels(["Имя", "Размер"])
        self.files.setUniformRowHeights(True)
        self.files.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.files.header().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.files.setIconSize(QSize(16, 16))
        self.files.itemDoubleClicked.connect(
            lambda it, _c: self._open_path(it.data(0, Qt.UserRole)) if it.data(0, Qt.UserRole) else None)
        lay.addWidget(self.files, 1)
        return w

    def _reload_files(self, repo: Repo):
        self.files.clear()
        flat = repo.head_flat()
        folder_icon = self._icons.icon(QFileIconProvider.Folder)
        file_icon = self._icons.icon(QFileIconProvider.File)
        nodes: dict[str, QTreeWidgetItem] = {}
        sizes: dict[str, int] = {}
        total = 0
        for path in sorted(flat, key=lambda p: (p.count("/") == 0, p.lower())):
            oid, size = flat[path]
            total += size
            parts = path.split("/")
            parent = None
            for i in range(len(parts) - 1):
                key = "/".join(parts[:i + 1])
                sizes[key] = sizes.get(key, 0) + size
                if key not in nodes:
                    it = QTreeWidgetItem([parts[i], ""])
                    it.setIcon(0, folder_icon)
                    (parent.addChild(it) if parent else self.files.addTopLevelItem(it))
                    nodes[key] = it
                parent = nodes[key]
            it = QTreeWidgetItem([parts[-1], human_size(size)])
            it.setIcon(0, file_icon)
            it.setData(0, Qt.UserRole, path)
            it.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)
            (parent.addChild(it) if parent else self.files.addTopLevelItem(it))
        for key, it in nodes.items():
            it.setText(1, human_size(sizes[key]))
            it.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)
        self.files_info.setText(f"{len(flat)} файлов, {human_size(total)} — состояние последнего коммита")

    def _open_path(self, rel: str):
        p = Path(self.root) / rel
        if p.exists():
            os.startfile(str(p))

    # ---- загрузка / обновление ---------------------------------------------------

    def load(self, root: str):
        self.root = root
        self.snap = None
        self._last_head = object()
        self.title.setText(Path(root).name)
        self.changes.clear()
        self.change_diff.clear()
        self.history.clear()
        self.files.clear()
        self.refresh(label="Загрузка проекта…")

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
            self._error(e)

        self.worker.submit(lambda: _snapshot(root), ok, err, label)

    def _auto_refresh(self):
        if self.isVisible() and self.window().isActiveWindow() and self.worker.idle:
            self.refresh()

    def _apply(self, snap: dict):
        self.snap = snap
        self.title.setText(snap["name"])
        text, color = STATE_TEXT[snap["state"]]
        self.state_label.setText(text)
        self.state_label.setStyleSheet(f"color: {color};" if color else "")
        self.merge_banner.setVisible(bool(snap["merge_head"]))

        # ветки
        self.branch_box.blockSignals(True)
        self.branch_box.clear()
        local = sorted(snap["refs"]["heads"])
        if snap["branch"] and snap["branch"] not in local:
            local.append(snap["branch"])
        if not snap["branch"]:
            self.branch_box.addItem(f"коммит {snap['head'][:10]}", ("commit", snap["head"]))
        for b in local:
            self.branch_box.addItem(b, ("local", b))
        remote_only = [b for b in sorted(snap["refs"]["remote"]) if b not in snap["refs"]["heads"]]
        for b in remote_only:
            self.branch_box.addItem(f"☁ {b}", ("remote", b))
        idx = self.branch_box.findData(("local", snap["branch"])) if snap["branch"] else 0
        self.branch_box.setCurrentIndex(max(idx, 0))
        self.branch_box.blockSignals(False)

        # изменения (сохраняем выделение)
        cur = self.changes.currentItem()
        cur_path = cur.data(Qt.UserRole)[1] if cur else None
        keys = [tuple(c) for c in snap["changes"]]
        old_keys = [self.changes.item(i).data(Qt.UserRole) for i in range(self.changes.count())]
        if keys != old_keys:
            self.changes.blockSignals(True)
            self.changes.clear()
            for kind, path in keys:
                mark, color, word = CHANGE_MARK[kind]
                it = QListWidgetItem(f"{mark}  {path}")
                it.setForeground(QColor(color))
                it.setToolTip(f"Файл {word}")
                it.setData(Qt.UserRole, (kind, path))
                self.changes.addItem(it)
                if path == cur_path:
                    self.changes.setCurrentItem(it)
            self.changes.blockSignals(False)
            self._show_change_diff(self.changes.currentItem())
        n = len(keys)
        self.changes_title.setText(f"Изменения: {n}" if n else "Изменений нет")
        self.btn_commit.setText(f"Зафиксировать ({n})" if n else "Зафиксировать")
        self.tabs.setTabText(0, f"Изменения ({n})" if n else "Изменения")

        if snap["head"] != self._last_head:
            self._last_head = snap["head"]
            repo = Repo(Path(self.root))
            self._reload_history(repo)
            self._reload_files(repo)

    # ---- операции ---------------------------------------------------------------------

    def _done(self, text: str):
        self.window().statusBar().showMessage(text, 8000)
        self.refresh()

    def _error(self, e: Exception):
        QMessageBox.warning(self, "Ошибка", friendly_error(e))
        self.refresh()

    def _report_merge(self, res):
        msg, conflicts = res
        if conflicts:
            QMessageBox.warning(
                self, "Конфликты при слиянии",
                "Одни и те же места изменены в обеих версиях:\n\n" + "\n".join("• " + c for c in conflicts[:30])
                + "\n\nОткройте эти файлы, оставьте нужный вариант между маркерами "
                  "<<<<<<< ======= >>>>>>> и нажмите «Зафиксировать».")
        self._done(msg)

    def _remote_op(self, op: str):
        if not self.root:
            return
        root = self.root

        def fn():
            repo = Repo(Path(root))
            r, c = self.worker.remote_and_key()
            if op == "push":
                return sync.push(repo, r, c), []
            res = ("", [])
            if repo.cfg.get("head_msg"):
                res = sync.pull(repo, r, c)
                if res[1] or op == "pull":
                    return res
            repo = Repo(Path(root))
            if repo.head() and repo.branch:
                return (res[0] + " " if res[0] else "") + sync.push(repo, r, c), []
            return res

        labels = {"push": "Отправка в Telegram…", "pull": "Получение из Telegram…",
                  "sync": "Синхронизация с Telegram…"}
        self.worker.submit(fn, self._report_merge, self._error, labels[op])

    def _dirty(self) -> bool:
        return bool(self.snap and self.snap["changes"])

    def _confirm_discard(self) -> bool | None:
        """None — отмена, True — отбросить изменения, False — изменений нет."""
        if not self._dirty():
            return False
        r = QMessageBox.question(
            self, "Незафиксированные изменения",
            "В папке есть незафиксированные изменения. Отбросить их и переключиться?\n\n"
            "Чтобы сохранить изменения, нажмите «Нет» и сначала зафиксируйте их.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        return True if r == QMessageBox.Yes else None

    def _checkout(self, target: str):
        force = self._confirm_discard()
        if force is None:
            self.refresh()
            return
        root = self.root
        self.worker.submit(lambda: Repo(Path(root)).checkout(target, force=force),
                           self._done, self._error, "Переключение…")

    def _branch_selected(self, index: int):
        kind, name = self.branch_box.itemData(index)
        if kind == "local" and name == (self.snap or {}).get("branch"):
            return
        if kind == "commit":
            return
        self._checkout(name)

    def _new_branch(self):
        name, ok = QInputDialog.getText(self, "Новая ветка", "Имя новой ветки (от текущего состояния):")
        if ok and name.strip():
            root, name = self.root, name.strip()
            self.worker.submit(lambda: Repo(Path(root)).checkout(name, create=True),
                               self._done, self._error, "Создание ветки…")

    def _merge_branch(self):
        if not self.snap:
            return
        cur = self.snap["branch"]
        names = sorted(set(self.snap["refs"]["heads"]) | set(self.snap["refs"]["remote"]))
        names = [n for n in names if n != cur]
        if not names:
            QMessageBox.information(self, "Слияние", "Нет других веток.")
            return
        name, ok = QInputDialog.getItem(self, "Слияние", f"Слить в «{cur}» ветку:", names, 0, False)
        if ok:
            root = self.root

            def fn():
                repo = Repo(Path(root))
                return repo.merge(repo.resolve(name), name)

            self.worker.submit(fn, self._report_merge, self._error, "Слияние…")

    def _delete_branch(self):
        if not self.snap:
            return
        names = [n for n in sorted(self.snap["refs"]["heads"]) if n != self.snap["branch"]]
        if not names:
            QMessageBox.information(self, "Удаление ветки", "Нет веток, которые можно удалить "
                                    "(текущую ветку удалить нельзя).")
            return
        name, ok = QInputDialog.getItem(self, "Удаление ветки", "Удалить локальную ветку:", names, 0, False)
        if ok:
            root = self.root
            self.worker.submit(lambda: (Repo(Path(root)).delete_branch(name), f"Ветка {name} удалена")[1],
                               self._done, self._error)
