"""Главное окно: боковая панель проектов, страница проекта, проекты в Telegram."""

import os
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QHeaderView, QInputDialog, QLabel,
                               QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox,
                               QProgressBar, QPushButton, QSplitter, QStackedWidget, QToolButton,
                               QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from .. import config, sync
from ..repo import DIRNAME, Repo
from .common import APP_NAME, friendly_error
from .project_page import ProjectPage


def _heading(text: str, size: int = 9, bold: bool = True) -> QLabel:
    lbl = QLabel(text)
    f = lbl.font()
    f.setPointSize(size)
    f.setBold(bold)
    lbl.setFont(f)
    return lbl


class CloudPage(QWidget):
    """Проекты, найденные в «Избранном»."""
    project_cloned = Signal(str)

    def __init__(self, worker, parent=None):
        super().__init__(parent)
        self.worker = worker
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        head = QHBoxLayout()
        head.addWidget(_heading("Проекты в «Избранном»", 15))
        head.addStretch(1)
        self.btn_refresh = QPushButton("Обновить")
        self.btn_refresh.clicked.connect(self.refresh)
        head.addWidget(self.btn_refresh)
        lay.addLayout(head)
        lay.addWidget(QLabel("Проекты, которые хранятся в вашем Telegram. Скачайте проект, "
                             "чтобы работать с ним на этом компьютере."))
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Проект", "Версия", "id"])
        self.tree.setRootIsDecorated(False)
        self.tree.setUniformRowHeights(True)
        self.tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tree.itemDoubleClicked.connect(lambda *_: self.clone())
        lay.addWidget(self.tree, 1)
        row = QHBoxLayout()
        b1 = QPushButton("Скачать проект…")
        b1.setToolTip("Скачать проект с историей и ветками, чтобы работать с ним")
        b1.clicked.connect(self.clone)
        b2 = QPushButton("Скачать папку или файл…")
        b2.setToolTip("Скачать часть проекта без истории")
        b2.clicked.connect(self.get_part)
        row.addWidget(b1)
        row.addWidget(b2)
        row.addStretch(1)
        lay.addLayout(row)
        self._loaded = False

    def showEvent(self, e):
        super().showEvent(e)
        if not self._loaded:
            self.refresh()

    def refresh(self):
        self._loaded = True

        def ok(projects):
            self.tree.clear()
            for p in projects:
                it = QTreeWidgetItem([p["name"], str(p["version"]), p["id"]])
                it.setData(0, Qt.UserRole, p)
                self.tree.addTopLevelItem(it)
            if not projects:
                it = QTreeWidgetItem(["Проектов пока нет — создайте проект и отправьте его", "", ""])
                it.setDisabled(True)
                self.tree.addTopLevelItem(it)

        self.worker.submit(lambda: sync.list_projects(self.worker.remote()), ok,
                           lambda e: QMessageBox.warning(self, "Ошибка", friendly_error(e)),
                           "Загрузка списка проектов…")

    def _selected(self):
        it = self.tree.currentItem()
        p = it.data(0, Qt.UserRole) if it else None
        if not p:
            QMessageBox.information(self, APP_NAME, "Выберите проект в списке.")
        return p

    def clone(self):
        p = self._selected()
        if not p:
            return
        parent = QFileDialog.getExistingDirectory(self, f"Куда скачать «{p['name']}»?")
        if not parent:
            return
        dest = Path(parent) / p["name"]
        if dest.exists() and any(dest.iterdir()):
            QMessageBox.warning(self, APP_NAME, f"Папка {dest} уже существует и не пуста.")
            return

        def fn():
            r, c = self.worker.remote_and_key()
            return str(sync.clone(r, c, p["id"], dest, log=lambda *_: None).root)

        self.worker.submit(fn, self.project_cloned.emit,
                           lambda e: QMessageBox.warning(self, "Ошибка", friendly_error(e)),
                           f"Скачивание «{p['name']}»…")

    def get_part(self):
        p = self._selected()
        if not p:
            return
        path, ok = QInputDialog.getText(
            self, "Скачать часть проекта",
            "Путь внутри проекта (например src/app или README.md).\nПусто — весь проект без истории:")
        if not ok:
            return
        dest = QFileDialog.getExistingDirectory(self, "Куда сохранить?")
        if not dest:
            return

        def fn():
            r, c = self.worker.remote_and_key()
            return sync.get(r, c, p["id"], path.strip(), Path(dest), log=lambda *_: None)

        def ok_(n):
            self.window().statusBar().showMessage(f"Скачано файлов: {n}", 8000)
            os.startfile(dest)

        self.worker.submit(fn, ok_, lambda e: QMessageBox.warning(self, "Ошибка", friendly_error(e)),
                           "Скачивание…")


class WelcomePage(QWidget):
    def __init__(self, on_new, on_open, on_cloud):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addStretch(1)
        t = _heading(APP_NAME, 26)
        t.setAlignment(Qt.AlignCenter)
        lay.addWidget(t)
        s = QLabel("Контроль версий в «Избранном» Telegram")
        s.setAlignment(Qt.AlignCenter)
        lay.addWidget(s)
        lay.addSpacing(24)
        for text, fn in (("Создать проект из папки…", on_new), ("Открыть проект…", on_open),
                         ("Скачать проект из Telegram", on_cloud)):
            b = QPushButton(text)
            b.setMinimumSize(280, 38)
            b.clicked.connect(fn)
            row = QHBoxLayout()
            row.addStretch(1)
            row.addWidget(b)
            row.addStretch(1)
            lay.addLayout(row)
        lay.addStretch(2)


class MainWindow(QMainWindow):
    logout_requested = Signal()

    def __init__(self, worker):
        super().__init__()
        self.worker = worker
        self.setWindowTitle(APP_NAME)
        self.resize(1200, 760)
        self.setMinimumSize(860, 520)

        split = QSplitter(Qt.Horizontal)
        split.setChildrenCollapsible(False)
        self.setCentralWidget(split)

        # ---- боковая панель ------------------------------------------------------
        side = QWidget()
        side.setObjectName("sidebar")
        side.setMinimumWidth(200)
        side.setMaximumWidth(360)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(10, 12, 10, 10)
        sl.addWidget(_heading(APP_NAME, 14))
        sl.addSpacing(6)
        sl.addWidget(_heading("ПРОЕКТЫ НА КОМПЬЮТЕРЕ", 8))
        self.project_list = QListWidget()
        self.project_list.setObjectName("projectList")
        self.project_list.currentItemChanged.connect(self._project_selected)
        self.project_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.project_list.customContextMenuRequested.connect(self._project_menu)
        sl.addWidget(self.project_list, 1)
        row = QHBoxLayout()
        b_new = QPushButton("Создать…")
        b_new.clicked.connect(self.new_project)
        b_open = QPushButton("Открыть…")
        b_open.clicked.connect(self.open_project)
        row.addWidget(b_new)
        row.addWidget(b_open)
        sl.addLayout(row)
        self.btn_cloud = QPushButton("☁  Проекты в Telegram")
        self.btn_cloud.setMinimumHeight(32)
        self.btn_cloud.clicked.connect(self.show_cloud)
        sl.addWidget(self.btn_cloud)
        sl.addSpacing(8)
        acc = QHBoxLayout()
        self.account_label = QLabel("…")
        self.account_label.setWordWrap(True)
        acc.addWidget(self.account_label, 1)
        menu_btn = QToolButton()
        menu_btn.setText("⋯")
        menu_btn.setPopupMode(QToolButton.InstantPopup)
        m = QMenu(self)
        m.addAction("Имя автора коммитов…", self._set_author)
        m.addSeparator()
        m.addAction("Выйти из аккаунта", self._logout)
        menu_btn.setMenu(m)
        acc.addWidget(menu_btn)
        sl.addLayout(acc)
        split.addWidget(side)

        # ---- содержимое ------------------------------------------------------------
        self.stack = QStackedWidget()
        self.welcome = WelcomePage(self.new_project, self.open_project, self.show_cloud)
        self.project_page = ProjectPage(worker)
        self.cloud_page = CloudPage(worker)
        self.cloud_page.project_cloned.connect(self._on_cloned)
        for w in (self.welcome, self.project_page, self.cloud_page):
            self.stack.addWidget(w)
        split.addWidget(self.stack)
        split.setStretchFactor(1, 1)
        split.setSizes([240, 960])

        # ---- строка состояния ------------------------------------------------------
        self.busy_label = QLabel()
        self.progress = QProgressBar()
        self.progress.setMaximumWidth(220)
        self.progress.setMaximumHeight(14)
        self.progress.setTextVisible(False)
        self.progress.hide()
        self.statusBar().addPermanentWidget(self.busy_label)
        self.statusBar().addPermanentWidget(self.progress)
        worker.bridge.busy.connect(self._on_busy)
        worker.bridge.progress.connect(self._on_progress)

        self.setStyleSheet("""
            #sidebar { background: palette(alternate-base); }
            #projectList { border: none; background: transparent; font-size: 10.5pt; }
            #projectList::item { padding: 7px 6px; border-radius: 6px; }
            QToolButton::menu-indicator { image: none; width: 0px; }
            QToolButton { padding: 3px 8px; }
        """)

        settings = QSettings("TGVC", "TGVC")
        if settings.value("geometry"):
            self.restoreGeometry(settings.value("geometry"))
        self._reload_projects()

    # ---- состояние ---------------------------------------------------------------------

    def closeEvent(self, e):
        QSettings("TGVC", "TGVC").setValue("geometry", self.saveGeometry())
        super().closeEvent(e)

    def set_account(self, name: str):
        self.account_label.setText(f"👤 {name}")

    def _on_busy(self, busy: bool, label: str):
        if busy and label:
            self.busy_label.setText(label)
            self.progress.setRange(0, 0)
            self.progress.show()
        elif not busy:
            self.busy_label.setText("")
            self.progress.hide()

    def _on_progress(self, label: str, cur: int, total: int):
        self.progress.show()
        if total:
            self.progress.setRange(0, 1000)
            self.progress.setValue(int(cur * 1000 / total))
            self.busy_label.setText(f"{label}: {cur * 100 // total}%  ({cur / 1048576:.1f} / {total / 1048576:.1f} МБ)")

    # ---- проекты -----------------------------------------------------------------------

    def _reload_projects(self, select: str | None = None):
        self.project_list.blockSignals(True)
        self.project_list.clear()
        for p in config.known_projects():
            it = QListWidgetItem(f"📁  {Path(p).name}")
            it.setToolTip(p)
            it.setData(Qt.UserRole, p)
            self.project_list.addItem(it)
            if select and Path(p) == Path(select).resolve():
                self.project_list.setCurrentItem(it)
        self.project_list.blockSignals(False)
        if select:
            self.open_path(select)
        elif not self.project_list.count():
            self.stack.setCurrentWidget(self.welcome)

    def _project_selected(self, item, _prev=None):
        if item:
            self.open_path(item.data(Qt.UserRole))

    def open_path(self, path: str):
        self.stack.setCurrentWidget(self.project_page)
        self.project_page.load(str(Path(path).resolve()))
        self.setWindowTitle(f"{Path(path).name} — {APP_NAME}")

    def _project_menu(self, pos):
        it = self.project_list.itemAt(pos)
        if not it:
            return
        path = it.data(Qt.UserRole)
        m = QMenu(self)
        m.addAction("Открыть в проводнике", lambda: os.startfile(path))
        m.addAction("Убрать из списка", lambda: (config.forget_project(path), self._reload_projects()))
        m.exec(self.project_list.mapToGlobal(pos))

    def new_project(self):
        folder = QFileDialog.getExistingDirectory(self, "Папка будущего проекта")
        if not folder:
            return
        if (Path(folder) / DIRNAME).exists():
            config.remember_project(folder)
            self._reload_projects(folder)
            return
        name, ok = QInputDialog.getText(self, "Новый проект", "Название проекта:", text=Path(folder).name)
        if not ok or not name.strip():
            return
        try:
            Repo.create(Path(folder), name.strip())
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "Ошибка", friendly_error(e))
            return
        config.remember_project(folder)
        self._reload_projects(folder)
        self.statusBar().showMessage("Проект создан. Опишите изменения и нажмите «Зафиксировать».", 10000)

    def open_project(self):
        folder = QFileDialog.getExistingDirectory(self, "Папка проекта")
        if not folder:
            return
        try:
            repo = Repo.find(Path(folder))
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, APP_NAME, friendly_error(e) + "\n\nЧтобы создать новый проект, нажмите «Создать…».")
            return
        config.remember_project(repo.root)
        self._reload_projects(str(repo.root))

    def show_cloud(self):
        self.project_list.clearSelection()
        self.project_list.setCurrentItem(None)
        self.stack.setCurrentWidget(self.cloud_page)
        self.setWindowTitle(APP_NAME)

    def _on_cloned(self, path: str):
        config.remember_project(path)
        self._reload_projects(path)
        self.statusBar().showMessage(f"Проект скачан в {path}", 10000)

    # ---- аккаунт ---------------------------------------------------------------------

    def _set_author(self):
        cfg = config.load_config()
        name, ok = QInputDialog.getText(self, "Автор коммитов", "Имя, которое будет в истории:",
                                        text=cfg.get("author", ""))
        if ok and name.strip():
            cfg["author"] = name.strip()
            config.save_config(cfg)

    def _logout(self):
        r = QMessageBox.question(self, "Выход", "Выйти из аккаунта Telegram на этом компьютере?\n"
                                 "Данные в «Избранном» и локальные проекты останутся.")
        if r == QMessageBox.Yes:
            self.logout_requested.emit()
