"""Страница «Хранилище»: просто файлы в «Избранном» — загрузить, посмотреть, скачать, удалить.

Без проектов и синхронизации: файл, загруженный на одном компьютере, сразу виден в списке на
любом другом, где открыт тот же аккаунт. Файлы с одинаковым именем — версии одного файла
(карточка — последняя, остальные — в «Версиях»); тот же самый файл повторно не загружается.
"""

import os
import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QPoint, QSize, Qt, Signal
from PySide6.QtGui import QActionGroup
from PySide6.QtWidgets import (QDialog, QFileDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMenu,
                               QMessageBox, QPushButton, QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
                               QWidget)

from .. import config, storage, telemetry
from ..i18n import plural, tr
from . import dialogs, theme
from .cards import CardView
from .common import friendly_error, human_size
from .browser import is_service
from .painting import icon, kind_of

REFRESH_EVERY = 30  # секунд: при возврате на страницу список перечитывается не чаще


def _downloads_dir() -> str:
    d = Path.home() / "Downloads"
    return str(d if d.is_dir() else Path.home())


class StoragePage(QWidget):
    message = Signal(str)

    def __init__(self, worker, parent=None, transfers=None):
        super().__init__(parent)
        self.setObjectName("page")
        self.worker = worker
        from .transfers import TransferManager
        self.transfers = transfers or TransferManager(worker, self)
        self.transfers.finished.connect(self._transfer_finished)
        self.transfers.failed.connect(
            lambda t: self.message.emit(tr("Не удалось: {name} — {error}", name=t.name, error=t.error)))
        self._uploaded = self._skipped = 0
        self.all_files: list[storage.StoredFile] = []   # все версии всех файлов
        self.files: list[storage.StoredFile] = []       # по одному на имя — последняя версия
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

        # строка сводки + вид: «глазик», фильтр по типу, сортировка — как в проектах
        cfg = config.load_config()
        self.show_service = bool(cfg.get("storage_show_service", False))
        self.kind_filter = "all"
        self.sort_key = cfg.get("storage_sort", "modified")
        self.sort_desc = bool(cfg.get("storage_sort_desc", True))  # по умолчанию — новые сверху
        bar = QHBoxLayout()
        bar.setSpacing(4)
        self.summary = QLabel()
        self.summary.setObjectName("muted")
        bar.addWidget(self.summary)
        bar.addStretch(1)
        self.btn_service = self._chip("eye", self._toggle_service)
        self.btn_service.setCheckable(True)
        self.btn_filter = self._chip("filter", None)
        self.btn_filter.setPopupMode(QToolButton.InstantPopup)
        self.btn_filter.setToolTip(tr("Показывать только файлы выбранного типа"))
        self.btn_sort = self._chip("sort", None)
        self.btn_sort.setPopupMode(QToolButton.InstantPopup)
        self.btn_sort.setToolTip(tr("Порядок файлов"))
        for b in (self.btn_service, self.btn_filter, self.btn_sort):
            bar.addWidget(b)
        lay.addLayout(bar)
        self._update_service_button()
        self._build_view_menus()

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
            self.all_files = files
            self.files = storage.group_versions(files)
            self._render()

        def err(e):
            self._loading = False
            self.summary.setText(friendly_error(e))

        self.worker.submit(fn, ok, err, tr("Чтение хранилища…") if force else "")

    # ---- вид: служебные файлы, фильтр, сортировка -------------------------------------------

    FILTERS = (("all", "Все файлы"), ("image", "Изображения"), ("video", "Видео"), ("audio", "Аудио"),
               ("doc", "Документы"), ("code", "Код"), ("archive", "Архивы"))
    SORTS = (("name", "По имени"), ("modified", "По дате загрузки"), ("size", "По размеру"), ("type", "По типу"))

    def _chip(self, ic: str, fn) -> QToolButton:
        b = QToolButton()
        b.setObjectName("viewChip")
        b.setIcon(icon(ic, theme.TEXT, 18))
        b.setIconSize(QSize(18, 18))
        if fn:
            b.clicked.connect(fn)
        return b

    def _build_view_menus(self):
        m = QMenu(self.btn_filter)
        g = QActionGroup(m)
        for key, text in self.FILTERS:
            a = m.addAction(tr(text), lambda k=key: self._set_kind_filter(k))
            a.setCheckable(True)
            a.setChecked(key == self.kind_filter)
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
        text = " " + tr(dict(self.FILTERS)[self.kind_filter])
        if self.kind_filter != "all" and shown is not None:
            text += f"  {shown}/{total}"
        self.btn_filter.setText(text)
        self.btn_filter.setProperty("active", self.kind_filter != "all")
        self.btn_filter.style().unpolish(self.btn_filter)
        self.btn_filter.style().polish(self.btn_filter)
        self.btn_sort.setText(" " + tr(dict(self.SORTS)[self.sort_key]) + (" ↓" if self.sort_desc else " ↑"))
        for b in (self.btn_filter, self.btn_sort):
            b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)

    def _update_service_button(self):
        on = self.show_service
        self.btn_service.setChecked(on)
        self.btn_service.setIcon(icon("eye" if on else "eye_off", theme.TEXT, 18))
        self.btn_service.setProperty("active", on)
        self.btn_service.style().unpolish(self.btn_service)
        self.btn_service.style().polish(self.btn_service)
        self.btn_service.setToolTip(
            tr("Служебные и скрытые файлы показаны (.env, .gitignore, desktop.ini…). Нажмите, чтобы скрыть.")
            if on else
            tr("Служебные и скрытые файлы скрыты (.env, .gitignore, desktop.ini…). Нажмите, чтобы показать."))

    def _toggle_service(self):
        self.show_service = not self.show_service
        cfg = config.load_config()
        cfg["storage_show_service"] = self.show_service
        config.save_config(cfg)
        telemetry.track("storage_service_files", shown=self.show_service)
        self._update_service_button()
        self._render()

    def _set_kind_filter(self, key: str):
        self.kind_filter = key
        telemetry.track("storage_filter", kind=key)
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
        telemetry.track("storage_sort", key=self.sort_key, desc=self.sort_desc)
        cfg = config.load_config()
        cfg.update(storage_sort=self.sort_key, storage_sort_desc=self.sort_desc)
        config.save_config(cfg)
        self._build_view_menus()
        self._render()

    def _visible(self, f) -> bool:
        name = f.name or ""
        if not self.show_service and f.readable and name and is_service(name):
            return False
        return self.kind_filter == "all" or kind_of(name) == self.kind_filter

    def _sorted(self, files: list) -> list:
        k = self.sort_key
        name = lambda f: (f.name or f.sid or "").lower()
        if k == "modified":
            key = lambda f: (f.uploaded or 0, name(f))
        elif k == "size":
            key = lambda f: (f.size or 0, name(f))
        elif k == "type":
            key = lambda f: (kind_of(f.name or ""), name(f).rsplit(".", 1)[-1] if "." in name(f) else "", name(f))
        else:
            key = name
        return sorted(files, key=key, reverse=self.sort_desc)

    def _render(self):
        q = self.search.text().strip().lower()
        found = [f for f in self.files if not q or q in (f.name or "").lower()]
        base = [f for f in found if self.show_service or not (f.readable and f.name and is_service(f.name))]
        shown = self._sorted([f for f in base if self._visible(f)])
        self._update_view_buttons(len(shown), len(base))
        hidden_service = len(found) - len(base)
        items = []
        for f in shown:
            cached = storage.cached(f) if f.complete and f.readable else None
            if not f.readable:
                title, sub = tr("Зашифрованный файл"), tr("зашифрован другим паролем")
            elif not f.complete:
                title, sub = f.name or f.sid, tr("загрузка не завершена — можно удалить")
            else:
                date = datetime.fromtimestamp(f.uploaded).strftime("%d.%m.%Y %H:%M") if f.uploaded else ""
                ver = f"v{f.version_no}" if len(f.versions) > 1 else ""
                title, sub = f.name, "  ·  ".join(x for x in (human_size(f.size), date, ver) if x)
            tip = f"{title}\n{sub}"
            if len(f.versions) > 1:
                tip += "\n" + tr("Версий: {n} — меню «⋯» → «Версии»", n=len(f.versions))
            it = {"kind": "file", "title": title, "subtitle": sub, "file": f,
                  "tooltip": tip + ("\n" + tr("Скачан на этот компьютер") if cached else "")}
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
        elif self.kind_filter != "all" and base:
            self.empty.setText(tr("В хранилище нет таких файлов ({kind}).",
                                  kind=tr(dict(self.FILTERS)[self.kind_filter]).lower()))
        elif hidden_service and not base:
            self.empty.setText(tr("Здесь только служебные и скрытые файлы — нажмите на «глазик», чтобы их показать."))
        else:
            self.empty.setText(tr("Ничего не найдено."))
        if not self._loading or self.files:
            total = sum(f.size for f in self.all_files if f.readable)  # в Telegram лежат все версии
            extra = len(self.all_files) - len(self.files)
            self.summary.setText(plural(len(self.files), "файл|файла|файлов")
                                 + ("  ·  " + tr("старых версий: {n}", n=extra) if extra else "")
                                 + "  ·  " + human_size(total) + "  ·  " + tr("хранится в «Избранном» Telegram"))

    # ---- действия -------------------------------------------------------------------------

    def choose_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self, tr("Выберите файлы для хранилища"), _downloads_dir())
        if paths:
            self.upload_paths(paths)

    def drop_area(self) -> QWidget:
        """Куда можно бросить файлы: список файлов (или надпись «пусто» на его месте)."""
        return self.view if self.view.isVisible() else self.empty

    def upload_paths(self, paths: list[str]):
        files = [p for p in paths if Path(p).is_file()]
        skipped = len(paths) - len(files)
        if not files:
            dialogs.information(self, tr("Хранилище"), tr("Папки в хранилище не загружаются — выберите сами файлы."))
            return
        self.transfers.add_uploads(files)  # по одному, с паузой и отменой — очередь внизу слева
        msg = tr("В очереди на загрузку: {n}", n=plural(len(files), "файл|файла|файлов"))
        if skipped:
            msg += "  ·  " + tr("папки пропущены: {n}", n=skipped)
        self.message.emit(msg)

    def _transfer_finished(self, t):
        if t.kind != "up":
            return
        if t.note:  # такой файл уже есть — не загружали
            self._skipped += 1
        else:
            self._uploaded += 1
        if not any(x.kind == "up" and x.state in ("queued", "active") for x in self.transfers.items):
            parts = []
            if self._uploaded:
                parts.append(tr("Загружено в хранилище: {n}", n=plural(self._uploaded, "файл|файла|файлов")))
            if self._skipped:
                parts.append(tr("уже были в хранилище, не загружены повторно: {n}", n=self._skipped))
            self.message.emit("  ·  ".join(parts))
            self._uploaded = self._skipped = 0
            self.refresh(force=True)

    def _download(self, f: storage.StoredFile, dest: Path, then, purpose: str):
        t, new = self.transfers.add_download(f, str(dest), purpose, then)
        if not new:  # двойной щелчок или повторное «Скачать» — второй раз файл не качается
            self.message.emit(tr("«{name}» уже в очереди скачивания — её видно внизу слева.", name=f.name))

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

        self._download(f, storage.cache_path(f), done, "open")

    def save_file(self, f: storage.StoredFile):
        if not self._usable(f):
            return
        name = f.name
        if f.versions and f is not f.versions[0]:  # старая версия — «Имя (v1).ext»
            p = Path(f.name)
            name = f"{p.stem} (v{f.version_no}){p.suffix}"
        dest, _ = QFileDialog.getSaveFileName(self, tr("Сохранить файл"), str(Path(_downloads_dir()) / name))
        if not dest:
            return
        self._download(f, Path(dest), lambda p: self.message.emit(tr("Файл сохранён: {path}", path=p)), "save")

    def delete_file(self, f: storage.StoredFile, only_this: bool = False, parent=None):
        """Удалить файл со всеми версиями или (only_this) одну версию."""
        name = f.name if f.readable else tr("Зашифрованный файл")
        victims = [f] if only_this or len(f.versions) <= 1 else list(f.versions)
        if only_this and len(f.versions) > 1:
            text = tr("Удалить версию v{v} файла «{name}» из хранилища? Она будет удалена из «Избранного» Telegram "
                      "на всех устройствах, восстановить её будет нельзя. Остальные версии останутся.",
                      v=f.version_no, name=name)
        elif len(victims) > 1:
            text = tr("Удалить «{name}» из хранилища вместе со всеми версиями ({n})? Файлы будут удалены из "
                      "«Избранного» Telegram на всех устройствах, восстановить их будет нельзя.",
                      name=name, n=len(victims))
        else:
            text = tr("Удалить «{name}» из хранилища? Файл будет удалён из «Избранного» Telegram "
                      "на всех устройствах, восстановить его будет нельзя.", name=name)
        r = dialogs.question(parent or self, tr("Удалить файл"), text)
        if r != QMessageBox.Yes:
            return False

        def fn():
            for v in victims:
                storage.delete(self.worker.remote(), v)

        def ok(_):
            self.message.emit(tr("Версия v{v} файла «{name}» удалена", v=f.version_no, name=name)
                              if only_this and len(f.versions) > 1 else tr("Файл «{name}» удалён", name=name))
            self.refresh(force=True)

        self.worker.submit(fn, ok, lambda e: dialogs.warning(self, tr("Ошибка"), friendly_error(e)),
                           tr("Удаление…"))
        return True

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
        if len(f.versions) > 1:
            m.addAction(icon("history", theme.TEXT, 16), tr("Версии ({n})…", n=len(f.versions)),
                        lambda: self.show_versions(f))
        m.addSeparator()
        m.addAction(icon("trash", theme.RED, 16), tr("Удалить"), lambda: self.delete_file(f))
        m.exec(gpos)

    def show_versions(self, f: storage.StoredFile):
        StorageVersionsDialog(self, f).exec()

    def _context_menu(self, pos):
        idx = self.view.indexAt(pos)
        if idx.isValid():
            self._menu(idx, self.view.viewport().mapToGlobal(pos))


class StorageVersionsDialog(QDialog):
    """Все версии файла хранилища: открыть, скачать, удалить одну версию."""

    def __init__(self, page: StoragePage, f: storage.StoredFile):
        super().__init__(page)
        self.page, self.f = page, f
        self.setWindowTitle(tr("Версии файла — {name}", name=f.name))
        self.resize(620, 380)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        t = QLabel(f.name)
        t.setObjectName("title")
        lay.addWidget(t)
        hint = QLabel(tr("Файл с тем же именем, загруженный снова, становится новой версией. "
                         "Каждая версия хранится в Telegram целиком."))
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        self.list = QTreeWidget()
        self.list.setObjectName("panel")
        self.list.setHeaderLabels([tr("Версия"), tr("Дата"), tr("Размер")])
        self.list.setRootIsDecorated(False)
        self.list.header().setSectionResizeMode(1, QHeaderView.Stretch)
        for v in f.versions:
            date = datetime.fromtimestamp(v.uploaded).strftime("%d.%m.%Y %H:%M") if v.uploaded else ""
            label = f"v{v.version_no}" + ("  · " + tr("последняя") if v is f.versions[0] else "")
            it = QTreeWidgetItem([label, date, human_size(v.size)])
            it.setData(0, Qt.UserRole, v.sid)
            self.list.addTopLevelItem(it)
        self.list.setCurrentItem(self.list.topLevelItem(0))
        self.list.itemDoubleClicked.connect(lambda *_: self._open())
        lay.addWidget(self.list, 1)
        row = QHBoxLayout()
        for text, fn in ((tr("Открыть"), self._open), (tr("Скачать…"), self._save)):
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

    def selected(self) -> storage.StoredFile | None:
        it = self.list.currentItem()
        sid = it.data(0, Qt.UserRole) if it else None
        return next((v for v in self.f.versions if v.sid == sid), None)

    def _open(self):
        v = self.selected()
        if v:
            self.page.open_file(v)

    def _save(self):
        v = self.selected()
        if v:
            self.page.save_file(v)

    def _delete(self):
        v = self.selected()
        if v:
            if self.page.delete_file(v, only_this=True, parent=self):
                self.accept()  # список перечитается — «Версии» можно открыть заново
