"""Страница «Хранилище»: просто файлы в «Избранном» — загрузить, посмотреть, скачать, удалить.

Без проектов, версий и синхронизации: файл, загруженный на одном компьютере, сразу виден
в списке на любом другом, где открыт тот же аккаунт.
"""

import os
import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QLabel, QLineEdit, QMenu, QMessageBox, QPushButton,
                               QToolButton, QVBoxLayout, QWidget)

from .. import storage
from ..i18n import plural, tr
from . import dialogs, theme
from .cards import CardView
from .common import friendly_error, human_size
from .painting import icon

REFRESH_EVERY = 30  # секунд: при возврате на страницу список перечитывается не чаще


def _downloads_dir() -> str:
    d = Path.home() / "Downloads"
    return str(d if d.is_dir() else Path.home())


class StoragePage(QWidget):
    message = Signal(str)

    def __init__(self, worker, parent=None):
        super().__init__(parent)
        self.setObjectName("page")
        self.worker = worker
        self.files: list[storage.StoredFile] = []
        self._loaded_at = 0.0
        self._loading = False

        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 16, 24, 12)
        lay.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(10)
        ic = QLabel()
        ic.setPixmap(icon("cloud", theme.TEXT, 22).pixmap(22, 22))
        head.addWidget(ic)
        title = QLabel(tr("Хранилище"))
        title.setObjectName("title")
        head.addWidget(title)
        head.addStretch(1)
        self.search = QLineEdit()
        self.search.setObjectName("search")
        self.search.setPlaceholderText(tr("Поиск по файлам…"))
        self.search.addAction(icon("search", theme.MUTED, 18), QLineEdit.LeadingPosition)
        self.search.setClearButtonEnabled(True)
        self.search.setFixedWidth(320)
        self.search.textChanged.connect(self._render)
        head.addWidget(self.search)
        head.addStretch(1)
        self.btn_upload = QPushButton("  " + tr("Загрузить файлы"))
        self.btn_upload.setObjectName("accent")
        self.btn_upload.setIcon(icon("upload", "#ffffff", 16))
        self.btn_upload.clicked.connect(self.choose_files)
        head.addWidget(self.btn_upload)
        more = QToolButton()
        more.setObjectName("flat")
        more.setIcon(icon("more", theme.TEXT, 18))
        more.setPopupMode(QToolButton.InstantPopup)
        m = QMenu(more)
        m.addAction(tr("Обновить список"), lambda: self.refresh(force=True))
        more.setMenu(m)
        head.addWidget(more)
        lay.addLayout(head)

        self.summary = QLabel()
        self.summary.setObjectName("muted")
        lay.addWidget(self.summary)

        self.view = CardView(auto_height=False)
        self.view.doubleClicked.connect(lambda idx: self.open_file(self.view.item_at(idx)["file"]))
        self.view.delegate.menu_requested.connect(self._menu)
        self.view.setContextMenuPolicy(Qt.CustomContextMenu)
        self.view.customContextMenuRequested.connect(self._context_menu)
        lay.addWidget(self.view, 1)

        self.empty = QLabel()
        self.empty.setObjectName("muted")
        self.empty.setAlignment(Qt.AlignCenter)
        self.empty.setWordWrap(True)
        lay.addWidget(self.empty, 1)
        self._render()

    # ---- список ---------------------------------------------------------------------------

    def showEvent(self, e):
        super().showEvent(e)
        self.refresh()

    def refresh(self, force: bool = False):
        if self._loading or (not force and time.time() - self._loaded_at < REFRESH_EVERY and self._loaded_at):
            return
        self._loading = True
        if not self.files:
            self.summary.setText(tr("Загрузка списка файлов…"))

        def fn():
            r, c = self.worker.remote_and_key()
            return storage.list_files(r, c)

        def ok(files):
            self._loading = False
            self._loaded_at = time.time()
            self.files = files
            self._render()

        def err(e):
            self._loading = False
            self.summary.setText(friendly_error(e))

        self.worker.submit(fn, ok, err, tr("Чтение хранилища…") if force else "")

    def _render(self):
        q = self.search.text().strip().lower()
        shown = [f for f in self.files if not q or q in (f.name or "").lower()]
        items = []
        for f in shown:
            cached = storage.cached(f) if f.complete and f.readable else None
            if not f.readable:
                title, sub = tr("Зашифрованный файл"), tr("зашифрован другим паролем")
            elif not f.complete:
                title, sub = f.name or f.sid, tr("загрузка не завершена — можно удалить")
            else:
                date = datetime.fromtimestamp(f.uploaded).strftime("%d.%m.%Y %H:%M") if f.uploaded else ""
                title, sub = f.name, "  ·  ".join(x for x in (human_size(f.size), date) if x)
            it = {"kind": "file", "title": title, "subtitle": sub, "file": f,
                  "tooltip": f"{title}\n{sub}" + ("\n" + tr("Скачан на этот компьютер") if cached else "")}
            if cached:  # превью картинок — для уже открытых на этом компьютере
                it["abs_path"] = str(cached)
                it["thumb_key"] = f"{cached}|{f.size}"
            items.append(it)
        self.view.set_items(items)
        self.view.setVisible(bool(items))
        self.empty.setVisible(not items)
        if not self.files:
            self.empty.setText(tr("Здесь пока пусто.\n\nЗагрузите файлы кнопкой «Загрузить файлы» или перетащите "
                                  "их в окно — они сохранятся в вашем «Избранном» Telegram и будут доступны "
                                  "в {app} на любом вашем компьютере.", app="T-Hub"))
        else:
            self.empty.setText(tr("Ничего не найдено."))
        if not self._loading or self.files:
            total = sum(f.size for f in self.files if f.readable)
            self.summary.setText(plural(len(self.files), "файл|файла|файлов") + "  ·  " + human_size(total)
                                 + "  ·  " + tr("хранится в «Избранном» Telegram"))

    # ---- действия -------------------------------------------------------------------------

    def choose_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self, tr("Выберите файлы для хранилища"), _downloads_dir())
        if paths:
            self.upload_paths(paths)

    def upload_paths(self, paths: list[str]):
        files = [p for p in paths if Path(p).is_file()]
        skipped = len(paths) - len(files)
        if not files:
            dialogs.information(self, tr("Хранилище"), tr("Папки в хранилище не загружаются — выберите сами файлы."))
            return
        total = len(files)
        bridge = self.worker.bridge

        def fn():
            r, c = self.worker.remote_and_key()
            for i, p in enumerate(files, 1):
                label = tr("Загрузка {name}", name=Path(p).name) + (f" ({i}/{total})" if total > 1 else "")
                storage.upload(r, c, p, lambda cur, tot, label=label: bridge.progress.emit(label, cur, tot))
            return total

        def ok(n):
            msg = tr("Загружено в хранилище: {n}", n=plural(n, "файл|файла|файлов"))
            if skipped:
                msg += "  ·  " + tr("папки пропущены: {n}", n=skipped)
            self.message.emit(msg)
            self.refresh(force=True)

        def err(e):
            dialogs.warning(self, tr("Ошибка"), friendly_error(e))
            self.refresh(force=True)  # часть файлов могла успеть загрузиться

        self.worker.submit(fn, ok, err, tr("Загрузка в хранилище…"))

    def _download(self, f: storage.StoredFile, dest: Path, then):
        bridge = self.worker.bridge
        label = tr("Скачивание {name}", name=f.name)

        def fn():
            r, c = self.worker.remote_and_key()
            return storage.download(r, c, f, dest, lambda cur, tot: bridge.progress.emit(label, cur, tot))

        self.worker.submit(fn, then, lambda e: dialogs.warning(self, tr("Ошибка"), friendly_error(e)), label)

    def open_file(self, f: storage.StoredFile):
        """Скачать во временную папку приложения (один раз) и открыть программой по умолчанию."""
        if not self._usable(f):
            return
        path = storage.cached(f)
        if path:
            os.startfile(path)
            return

        def done(p):
            self._render()  # появится превью картинки
            os.startfile(p)

        self._download(f, storage.cache_path(f), done)

    def save_file(self, f: storage.StoredFile):
        if not self._usable(f):
            return
        dest, _ = QFileDialog.getSaveFileName(self, tr("Сохранить файл"), str(Path(_downloads_dir()) / f.name))
        if not dest:
            return
        self._download(f, Path(dest), lambda p: self.message.emit(tr("Файл сохранён: {path}", path=p)))

    def delete_file(self, f: storage.StoredFile):
        name = f.name if f.readable else tr("Зашифрованный файл")
        r = dialogs.question(self, tr("Удалить файл"),
                             tr("Удалить «{name}» из хранилища? Файл будет удалён из «Избранного» Telegram "
                                "на всех устройствах, восстановить его будет нельзя.", name=name))
        if r != QMessageBox.Yes:
            return

        def fn():
            storage.delete(self.worker.remote(), f)

        def ok(_):
            self.message.emit(tr("Файл «{name}» удалён", name=name))
            self.refresh(force=True)

        self.worker.submit(fn, ok, lambda e: dialogs.warning(self, tr("Ошибка"), friendly_error(e)),
                           tr("Удаление…"))

    def _usable(self, f: storage.StoredFile) -> bool:
        if f.complete and f.readable:
            return True
        dialogs.information(self, tr("Хранилище"),
                            tr("Этот файл загружен не полностью — его можно только удалить.") if f.readable else
                            tr("Файл зашифрован другим паролем шифрования — открыть его нельзя, можно только удалить."))
        return False

    def _menu(self, index, gpos: QPoint):
        it = self.view.item_at(index)
        if not it:
            return
        f = it["file"]
        m = QMenu(self)
        ok = f.complete and f.readable
        a = m.addAction(icon("external", theme.TEXT, 16), tr("Открыть"), lambda: self.open_file(f))
        a.setEnabled(ok)
        a = m.addAction(icon("download", theme.TEXT, 16), tr("Скачать…"), lambda: self.save_file(f))
        a.setEnabled(ok)
        m.addSeparator()
        m.addAction(icon("trash", theme.RED, 16), tr("Удалить"), lambda: self.delete_file(f))
        m.exec(gpos)

    def _context_menu(self, pos):
        idx = self.view.indexAt(pos)
        if idx.isValid():
            self._menu(idx, self.view.viewport().mapToGlobal(pos))
