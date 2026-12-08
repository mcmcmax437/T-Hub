"""Окно «Изменения и история» проекта и окно истории одного файла."""

import os
import tempfile
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (QCheckBox, QDialog, QFileDialog, QHBoxLayout, QHeaderView,
                               QLabel, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit,
                               QPushButton, QSplitter, QTabWidget, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from .. import config, sync, telemetry
from ..i18n import tr, tr_msg
from ..objects import LARGE
from ..repo import Repo
from . import dialogs, theme
from .common import MAX_DIFF_BYTES, DiffView, friendly_error, human_size, human_time, make_diff

CHANGE_MARK = {"A": ("+", theme.GREEN, tr("Файл добавлен")), "M": ("~", theme.YELLOW, tr("Файл изменён")),
               "D": ("−", theme.RED, tr("Файл удалён"))}


def auto_push() -> bool:
    return config.load_config().get("auto_push", True)


class VersionsWindow(QDialog):
    """Незафиксированные изменения (+ фиксация) и история коммитов."""
    changed = Signal(str)  # сообщение для строки состояния; проект нужно обновить

    def __init__(self, worker, parent=None):
        super().__init__(parent)
        self.worker = worker
        self.root: str | None = None
        self.snap: dict | None = None
        self._head = object()
        self.setWindowTitle(tr("Изменения и история"))
        self.resize(1100, 700)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        self.tabs = QTabWidget()
        lay.addWidget(self.tabs)
        self.tabs.addTab(self._build_changes(), tr("Изменения"))
        self.tabs.addTab(self._build_history(), tr("История"))

    # ---- данные ----------------------------------------------------------------------

    def set_project(self, root: str, snap: dict):
        if root != self.root:
            self._head = object()
        self.root, self.snap = root, snap
        self.setWindowTitle(tr("{name} — изменения и история", name=snap['name']))
        self.merge_banner.setVisible(bool(snap["merge_head"]))
        cur = self.changes.currentItem()
        cur_path = cur.data(Qt.UserRole)[1] if cur else None
        keys = [tuple(c) for c in snap["changes"]]
        old = [self.changes.item(i).data(Qt.UserRole) for i in range(self.changes.count())]
        if keys != old:
            self.changes.blockSignals(True)
            self.changes.clear()
            for kind, path in keys:
                mark, color, word = CHANGE_MARK[kind]
                it = QListWidgetItem(f"{mark}  {path}")
                it.setForeground(QColor(color))
                it.setToolTip(word)
                it.setData(Qt.UserRole, (kind, path))
                self.changes.addItem(it)
                if path == cur_path:
                    self.changes.setCurrentItem(it)
            self.changes.blockSignals(False)
            self._show_change_diff(self.changes.currentItem())
        n = len(keys)
        self.changes_title.setText(tr("Изменённых файлов: {n}", n=n) if n else tr("Все изменения зафиксированы"))
        self.btn_commit.setText(tr("Сохранить версию ({n})", n=n) if n else tr("Сохранить версию"))
        self.tabs.setTabText(0, tr("Изменения ({n})", n=n) if n else tr("Изменения"))
        if snap["head"] != self._head:
            self._head = snap["head"]
            self._reload_history()

    def _repo(self) -> Repo:
        return Repo(Path(self.root))

    # ---- изменения -------------------------------------------------------------------------

    def _build_changes(self) -> QWidget:
        w = QWidget()
        outer = QVBoxLayout(w)
        outer.setContentsMargins(0, 8, 0, 0)
        self.merge_banner = QLabel(tr("Идёт слияние с конфликтами. Исправьте отмеченные файлы "
                                      "(маркеры <<<<<<< ======= >>>>>>>) и сохраните версию."))
        self.merge_banner.setWordWrap(True)
        self.merge_banner.setObjectName("banner")
        self.merge_banner.hide()
        outer.addWidget(self.merge_banner)
        split = QSplitter(Qt.Horizontal)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 8, 0)
        self.changes_title = QLabel()
        self.changes_title.setObjectName("muted")
        ll.addWidget(self.changes_title)
        self.changes = QListWidget()
        self.changes.setObjectName("panel")
        self.changes.setUniformItemSizes(True)
        self.changes.currentItemChanged.connect(self._show_change_diff)
        ll.addWidget(self.changes, 1)
        self.commit_msg = QPlainTextEdit()
        self.commit_msg.setPlaceholderText(tr("Что изменилось? (Ctrl+Enter — сохранить)"))
        self.commit_msg.setFixedHeight(80)
        ll.addWidget(self.commit_msg)
        row = QHBoxLayout()
        self.push_after = QCheckBox(tr("Сразу отправить в Telegram"))
        self.push_after.setChecked(auto_push())
        row.addWidget(self.push_after)
        row.addStretch(1)
        self.btn_commit = QPushButton(tr("Сохранить версию"))
        self.btn_commit.setObjectName("accent")
        self.btn_commit.clicked.connect(self._commit)
        row.addWidget(self.btn_commit)
        ll.addLayout(row)
        QShortcut(QKeySequence("Ctrl+Return"), self.commit_msg, activated=self._commit)
        split.addWidget(left)
        self.change_diff = DiffView()
        split.addWidget(self.change_diff)
        split.setSizes([360, 700])
        outer.addWidget(split, 1)
        return w

    def _show_change_diff(self, item, _prev=None):
        if not item or not self.root:
            self.change_diff.clear()
            return
        _kind, path = item.data(Qt.UserRole)
        repo = self._repo()
        flat = repo.head_flat()
        fp = Path(self.root) / path
        old_size = flat[path][1] if path in flat else 0
        new_size = fp.stat().st_size if fp.exists() else 0
        if max(old_size, new_size) > MAX_DIFF_BYTES:
            self.change_diff.setPlainText(
                tr("Файл слишком большой для построчного просмотра: {old} → {new}",
                   old=human_size(old_size), new=human_size(new_size)))
            return
        before = repo.store.read_file_bytes(flat[path][0]) if path in flat else None
        after = fp.read_bytes() if fp.exists() else None
        self.change_diff.setPlainText(make_diff(before, after, path))

    def _commit(self):
        if not self.snap:
            return
        msg = self.commit_msg.toPlainText().strip()
        if not self.snap["changes"] and not self.snap["merge_head"]:
            dialogs.information(self, tr("Нечего сохранять"), tr("Изменений нет."))
            return
        if not msg:
            self.commit_msg.setFocus()
            self.commit_msg.setPlaceholderText(tr("Сначала опишите, что изменилось"))
            return
        root, push = self.root, self.push_after.isChecked()

        def fn():
            repo = Repo(Path(root))
            cid = repo.commit(msg)
            if cid and push and repo.branch:
                r, c = self.worker.remote_and_key()
                return (tr("Версия {id} сохранена.", id=cid[:10]) + " "
                        + tr_msg(sync.push(repo, r, c, log=lambda *_: None)))
            return tr("Версия {id} сохранена.", id=cid[:10]) if cid else tr("Изменений нет.")

        def ok(text):
            self.commit_msg.clear()
            self.changed.emit(text)

        self.worker.submit(fn, ok, self._error, tr("Сохранение версии…"))

    # ---- история ----------------------------------------------------------------------------

    def _build_history(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        row = QHBoxLayout()
        b1 = QPushButton(tr("Открыть эту версию"))
        b1.setToolTip(tr("Переключить папку проекта на выбранную версию (только просмотр)"))
        b1.clicked.connect(self._checkout_commit)
        b2 = QPushButton(tr("Новая ветка отсюда…"))
        b2.clicked.connect(self._branch_from_commit)
        row.addWidget(b1)
        row.addWidget(b2)
        row.addStretch(1)
        lay.addLayout(row)
        vs = QSplitter(Qt.Vertical)
        self.history = QTreeWidget()
        self.history.setObjectName("panel")
        self.history.setHeaderLabels([tr("Описание"), tr("Автор"), tr("Дата"), tr("Версия")])
        self.history.setRootIsDecorated(False)
        self.history.setUniformRowHeights(True)
        self.history.header().setSectionResizeMode(0, QHeaderView.Stretch)
        for i in (1, 2, 3):
            self.history.header().setSectionResizeMode(i, QHeaderView.ResizeToContents)
        self.history.currentItemChanged.connect(self._show_commit)
        vs.addWidget(self.history)
        hs = QSplitter(Qt.Horizontal)
        self.commit_files = QListWidget()
        self.commit_files.setObjectName("panel")
        self.commit_files.currentItemChanged.connect(self._show_commit_file)
        hs.addWidget(self.commit_files)
        self.commit_diff = DiffView()
        self.commit_diff.setPlaceholderText(tr("Выберите версию и файл"))
        hs.addWidget(self.commit_diff)
        hs.setSizes([320, 700])
        vs.addWidget(hs)
        vs.setSizes([300, 330])
        lay.addWidget(vs, 1)
        return w

    def _reload_history(self):
        repo = self._repo()
        marks: dict[str, list[str]] = {}
        for b, c in repo.refs["heads"].items():
            marks.setdefault(c, []).append(b)
        for b, c in repo.refs["remote"].items():
            marks.setdefault(c, []).append(f"☁ {b}")
        self.history.clear()
        head = repo.head()
        items = []
        for cid, c in repo.log(limit=1000):
            msg = (c["message"] or "").splitlines()[0] if c["message"] else ""
            tags = marks.get(cid)
            it = QTreeWidgetItem([(f"[{', '.join(tags)}]  " if tags else "") + msg, c["author"],
                                  human_time(c["time"]), cid[:10]])
            it.setData(0, Qt.UserRole, cid)
            if cid == head:
                f = it.font(0)
                f.setBold(True)
                it.setFont(0, f)
            if len(c["parents"]) > 1:
                it.setForeground(0, QColor(theme.LINK))
            items.append(it)
        self.history.addTopLevelItems(items)
        self.commit_files.clear()
        self.commit_diff.clear()

    def _show_commit(self, item, _prev=None):
        self.commit_files.clear()
        self.commit_diff.clear()
        if not item:
            return
        repo = self._repo()
        cid = item.data(0, Qt.UserRole)
        c = repo.read_commit(cid)
        self.commit_diff.setPlainText(f"{tr('Версия')} {cid}\n{tr('Автор')}: {c['author']}\n"
                                     f"{tr('Дата')}: {human_time(c['time'])}\n\n{c['message']}")
        for kind, path, old, new in repo.commit_changes(cid):
            mark, color, word = CHANGE_MARK[kind]
            li = QListWidgetItem(f"{mark}  {path}")
            li.setForeground(QColor(color))
            li.setToolTip(word)
            li.setData(Qt.UserRole, (path, old, new))
            self.commit_files.addItem(li)

    def _show_commit_file(self, item, _prev=None):
        if not item:
            return
        path, old, new = item.data(Qt.UserRole)
        repo = self._repo()
        if any(o and repo.store.get(o)[0] == LARGE for o in (old, new)):
            self.commit_diff.setPlainText(tr("Файл слишком большой для построчного просмотра."))
            return
        rd = lambda oid: repo.store.read_file_bytes(oid) if oid else None
        self.commit_diff.setPlainText(make_diff(rd(old), rd(new), path))

    def _selected_commit(self) -> str | None:
        it = self.history.currentItem()
        if not it:
            dialogs.information(self, tr("История"), tr("Выберите версию в списке."))
            return None
        return it.data(0, Qt.UserRole)

    def _checkout_commit(self):
        cid = self._selected_commit()
        if not cid:
            return
        force = False
        if self.snap and self.snap["changes"]:
            r = dialogs.question(self, tr("Незафиксированные изменения"),
                                 tr("Есть несохранённые изменения. Отбросить их и открыть выбранную версию?"),
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if r != QMessageBox.Yes:
                return
            force = True
        root = self.root
        self.worker.submit(lambda: Repo(Path(root)).checkout(cid, force=force), self.changed.emit, self._error,
                           tr("Переключение версии…"))

    def _branch_from_commit(self):
        cid = self._selected_commit()
        if not cid:
            return
        name, ok = dialogs.get_text(self, tr("Новая ветка"), tr("Имя ветки (от версии {id}):", id=cid[:10]))
        if ok and name.strip():
            root, name = self.root, name.strip()

            def fn():
                repo = Repo(Path(root))
                repo.create_branch(name, cid)
                return repo.checkout(name)

            self.worker.submit(fn, self.changed.emit, self._error, tr("Создание ветки…"))

    def _error(self, e):
        telemetry.error(e, "versions")
        dialogs.warning(self, tr("Ошибка"), friendly_error(e))
        self.changed.emit("")


class FileHistoryDialog(QDialog):
    """Все версии одного файла: открыть, сохранить как, восстановить."""
    restored = Signal(str)

    def __init__(self, root: str, rel: str, parent=None, worker=None):
        super().__init__(parent)
        self.root, self.rel = root, rel
        self.worker = worker
        self.repo = Repo(Path(root))
        self.setWindowTitle(tr("Версии файла — {name}", name=Path(rel).name))
        self.resize(760, 460)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        t = QLabel(rel)
        t.setObjectName("title")
        lay.addWidget(t)
        self.list = QTreeWidget()
        self.list.setObjectName("panel")
        self.list.setHeaderLabels([tr("Версия"), tr("Описание"), tr("Дата"), tr("Размер")])
        self.list.setRootIsDecorated(False)
        self.list.header().setSectionResizeMode(1, QHeaderView.Stretch)
        lay.addWidget(self.list, 1)
        row = QHBoxLayout()
        for text, fn in ((tr("Открыть"), self._open), (tr("Сохранить как…"), self._save_as),
                         (tr("Восстановить эту версию"), self._restore)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            row.addWidget(b)
        self.btn_delete = QPushButton(tr("Удалить версию"))
        self.btn_delete.setObjectName("dangerOutline")
        self.btn_delete.clicked.connect(self._delete)
        row.addWidget(self.btn_delete)
        row.addStretch(1)
        close = QPushButton(tr("Закрыть"))
        close.clicked.connect(self.accept)
        row.addWidget(close)
        lay.addLayout(row)
        self.list.currentItemChanged.connect(lambda *_: self._update_buttons())
        self._load()

    def _load(self):
        self.repo = Repo(Path(self.root))
        self.list.clear()
        versions = self.repo.file_history(self.rel)
        current = self.repo.head_flat().get(self.rel)
        self._current_oid = current[0] if current else None
        n = len(versions)
        for i, (cid, c, oid, size) in enumerate(versions):
            label = f"v{n - i}" + ("  · " + tr("текущая") if oid == self._current_oid else "")
            it = QTreeWidgetItem([label, (c["message"] or "").splitlines()[0] if c["message"] else "",
                                  human_time(c["time"]), human_size(size)])
            it.setData(0, Qt.UserRole, (cid, oid))
            self.list.addTopLevelItem(it)
        if not versions:
            self.list.addTopLevelItem(QTreeWidgetItem(["", tr("Файл ещё не сохранялся в истории"), "", ""]))
        else:
            self.list.setCurrentItem(self.list.topLevelItem(0))
        self._update_buttons()

    def _update_buttons(self):
        it = self.list.currentItem()
        data = it.data(0, Qt.UserRole) if it else None
        is_current = bool(data) and data[1] == self._current_oid
        self.btn_delete.setEnabled(bool(data) and not is_current)
        self.btn_delete.setToolTip(tr("Текущую версию удалить нельзя — сначала восстановите другую")
                                   if is_current else tr("Удалить эту версию файла из истории"))

    def _delete(self):
        d = self._selected()
        if not d or d[1] == self._current_oid:
            return
        name = Path(self.rel).name
        pushed = bool(self.repo.cfg.get("head_msg"))
        text = tr("Версия файла «{name}» будет удалена из истории проекта. Это нельзя отменить.",
                  name=name)
        if pushed:
            text += "\n\n" + tr("История в Telegram тоже обновится. В проекте без шифрования документ этой "
                                 "версии удалится из «Избранного»; в зашифрованном — данные станут "
                                 "недоступны, но место освободится только после очистки (в планах).")
        if dialogs.question(self, tr("Удалить версию?"), text) != QMessageBox.Yes:
            return
        root, rel, oid = self.root, self.rel, d[1]
        worker = self.worker

        def fn():
            repo = Repo(Path(root))
            n = repo.delete_file_version(rel, oid)
            telemetry.track("delete_version")
            if not n:
                return tr("Эта версия уже удалена.")
            text = tr("Версия удалена из истории.")
            if repo.cfg.get("head_msg") and worker is not None:
                r, c = worker.remote_and_key()
                branches = [b for b in repo.refs["heads"] if b in repo.refs["remote"]] or None
                forget = () if repo.references(oid) else (oid,)
                sync.push(repo, r, c, branches=branches, log=lambda *_: None, force=True, forget=forget)
                text += " " + tr("История в Telegram обновлена.")
            return text

        def ok(msg):
            self.btn_delete.setEnabled(True)
            self.restored.emit(msg)
            self._load()

        def err(e):
            self._load()
            dialogs.warning(self, tr("Ошибка"), friendly_error(e))

        self.btn_delete.setEnabled(False)
        if worker is None:
            try:
                ok(fn())
            except Exception as e:  # noqa: BLE001
                err(e)
        else:
            worker.submit(fn, ok, err, tr("Удаление версии…"))

    def _selected(self):
        it = self.list.currentItem()
        data = it.data(0, Qt.UserRole) if it else None
        if not data:
            dialogs.information(self, tr("Версии"), tr("Выберите версию."))
        return data

    def _open(self):
        d = self._selected()
        if d:
            tmp = Path(tempfile.gettempdir()) / "tgvc-versions" / d[0][:10] / Path(self.rel).name
            self.repo.store.write_file(d[1], tmp)
            os.startfile(str(tmp))

    def _save_as(self):
        d = self._selected()
        if d:
            dest, _ = QFileDialog.getSaveFileName(self, tr("Сохранить версию как"), Path(self.rel).name)
            if dest:
                self.repo.store.write_file(d[1], Path(dest))

    def _restore(self):
        d = self._selected()
        if not d:
            return
        r = dialogs.question(self, tr("Восстановить версию"),
                             tr("Заменить текущий файл выбранной версией?") + "\n"
                             + tr("Текущее содержимое останется в истории, если оно было сохранено."))
        if r == QMessageBox.Yes:
            self.repo.store.write_file(d[1], Path(self.root) / self.rel)
            telemetry.track("restore_version")
            self.restored.emit(tr("Восстановлена версия файла {name}", name=Path(self.rel).name))
            self.accept()
