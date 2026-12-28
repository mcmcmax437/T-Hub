"""Главное окно: боковая панель, проекты (локальные и из Telegram), избранное, настройки."""

import json
import os
import re
import shutil
import zlib
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, QRectF, QSettings, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QKeySequence, QPainter, QPalette, QPixmap, QShortcut
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QFileDialog, QFrame, QHBoxLayout,
                               QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox, QProgressBar,
                               QPushButton, QSplitter, QSplitterHandle, QStackedWidget, QToolButton, QTreeWidget,
                               QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from .. import accounts, __version__, config, sync, telemetry
from .. import admin as admin_access
from ..i18n import plural, tr, tr_msg
from ..repo import DIRNAME, Repo
from . import dialogs, theme
from .browser import ProjectBrowser, files_word, folders_word
from .settings_page import SettingsPage, default_projects_dir
from .cards import CardView
from .common import APP_NAME, friendly_error
from .effects import DropOverlay
from .panes import PaneSplitter
from .transfers import TransferManager, TransfersPopup
from .upload_queue import UploadQueuePopup, summary
from .ads import AdBanner, ProDialog, run_bg
from .. import monetization
from .painting import icon
from .versions import auto_push
from .anim_widgets import ThemeSwitch
from .stats_page import StatsPage
from .storage_page import StoragePage
from . import folder_style
from . import autosync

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


_UPD_CACHE: dict = {}


def pending_updates(path: str) -> int:
    """Число версий в Telegram, которых нет в папке проекта (после последней проверки; без сети)."""
    from .changes_panel import incoming_outgoing
    try:
        repo = Repo(Path(path))
        if not repo.branch:
            return 0
        head, tip = repo.head(), repo.refs["remote"].get(repo.branch)
        key = (path, head, tip)
        if key not in _UPD_CACHE:
            _UPD_CACHE[key] = len(incoming_outgoing(repo, head, tip)[0])
        return _UPD_CACHE[key]
    except Exception:  # noqa: BLE001 — папка удалена или повреждена
        return 0


def startup_check(worker) -> list[dict]:
    """При запуске: только проверить Telegram (описания версий, файлы в папках не меняются).
    Возвращает проекты, где есть новые версии с других компьютеров, — скачивает их пользователь сам."""
    from .changes_panel import incoming_outgoing
    r, c = worker.remote_and_key()
    quiet = lambda *_: None
    found = []
    for path in config.known_projects():
        try:
            repo = Repo(Path(path))
            if not repo.cfg.get("head_msg") or not repo.branch:
                continue
            rp = sync.fetch(repo, r, c, log=quiet)
            if rp is None:
                continue
            tip, head = rp.head["refs"].get(repo.branch), repo.head()
            incoming, _out = incoming_outgoing(repo, head, tip)
            if not incoming:
                continue
            found.append({"path": path, "name": repo.cfg.get("name", Path(path).name), "count": len(incoming),
                          "fast": not repo.cfg.get("merge_head") and (not head or repo.is_ancestor(head, tip))})
        except Exception:  # noqa: BLE001 — один сбойный проект не мешает остальным
            continue
    return found


def dropped_paths(mime) -> list[str]:
    """Локальные файлы и папки из перетаскивания (ссылки и текст не принимаем)."""
    if not mime.hasUrls():
        return []
    return [u.toLocalFile() for u in mime.urls() if u.isLocalFile() and u.toLocalFile()
            and Path(u.toLocalFile()).exists()]


def _trackable(folder: str) -> bool:
    """Папку можно отслеживать на месте, если это не корень диска и не домашняя/системная папка."""
    p = Path(folder).resolve()
    home = Path.home().resolve()
    banned = {home, home / "Desktop", home / "Documents", home / "Downloads", home / "Pictures",
              home / "OneDrive", Path(os.environ.get("SystemRoot", "C:/Windows")).resolve()}
    return p.parent != p and p not in banned and home not in [p] and not str(p).startswith(str(config.home()))


def safe_folder_name(name: str) -> str:
    return re.sub(r'[<>:"/\\|?*]+', "_", name).strip(" .") or "Project"


class _ClickFrame(QFrame):
    """Рамка, которая сообщает о щелчке (блок прогресса внизу боковой панели)."""
    clicked = Signal()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(e)


class FolderTree(QTreeWidget):
    """Дерево папок: выделение и наведение — одна скруглённая полоса на всю строку."""

    def drawRow(self, painter, option, index):
        from PySide6.QtGui import QPainter, QPainterPath
        from PySide6.QtWidgets import QStyle, QStyleOptionViewItem
        opt = QStyleOptionViewItem(option)
        sel = self.selectionModel().isSelected(index)
        hov = bool(option.state & QStyle.State_MouseOver)
        if sel or hov:
            r = opt.rect
            path = QPainterPath()
            path.addRoundedRect(QRectF(2, r.y() + 1, self.viewport().width() - 4, r.height() - 2), 6, 6)
            painter.save()
            painter.setRenderHint(QPainter.Antialiasing)
            painter.fillPath(path, QColor(theme.SELECTED if sel else theme.HOVER))
            painter.restore()
        opt.state &= ~(QStyle.State_Selected | QStyle.State_MouseOver)
        super().drawRow(painter, opt, index)


class DropFilter(QObject):
    """Ловит перетаскивание файлов над главным окном (включая поля ввода и списки).

    Бросить можно только в зону файлов текущей страницы (MainWindow.drop_area): там видна подложка,
    над остальным окном (боковая панель, заголовок) курсор показывает «нельзя».
    """

    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self._hide = QTimer(self)
        self._hide.setSingleShot(True)
        self._hide.setInterval(80)  # переход курсора между виджетами не должен мигать подложкой
        self._hide.timeout.connect(lambda: self.win.drop_overlay.hide())

    def eventFilter(self, obj, ev):
        t = ev.type()
        if t not in (QEvent.DragEnter, QEvent.DragMove, QEvent.DragLeave, QEvent.Drop):
            return False
        if not isinstance(obj, QWidget) or obj.window() is not self.win:
            return False
        if t == QEvent.DragLeave:
            self._hide.start()
            return False
        paths = dropped_paths(ev.mimeData())
        if not paths:
            return False
        zone = self.win.drop_zone(obj.mapToGlobal(ev.position().toPoint()))
        inside = zone is not None
        if t == QEvent.DragEnter:
            ev.setDropAction(Qt.CopyAction)
            ev.accept()  # принять вход всегда — иначе не придут движения, когда курсор дойдёт до зоны
        elif inside:
            ev.setDropAction(Qt.CopyAction)
            ev.accept()
        else:
            ev.ignore()
        if t == QEvent.Drop:
            self._hide.stop()
            self.win.drop_overlay.hide()
            if inside:
                QTimer.singleShot(0, lambda: self.win.handle_drop(paths, zone[1]))
        elif inside:
            self._hide.stop()
            self.win.show_drop_overlay(zone)
        else:
            self._hide.start()
        return True


class MainWindow(QMainWindow):
    logout_requested = Signal()
    reset_requested = Signal()
    restart_requested = Signal()
    theme_changed = Signal()   # тему сменили — app.py пересобирает окно в новых цветах

    def __init__(self, worker):
        super().__init__()
        self.worker = worker
        self.cloud_projects: list[dict] = []
        self.current: str | None = None
        self.favorites_mode = False
        self.setWindowTitle(APP_NAME)
        self.resize(1320, 840)
        self.setMinimumSize(980, 620)
        self._startup_synced = False
        self._updates: dict[str, int] = {}   # проект → сколько новых версий ждёт в Telegram
        self._check_timer = QTimer(self)
        self._check_timer.setInterval(5 * 60 * 1000)
        self._check_timer.timeout.connect(self._periodic_check)
        self._check_timer.start()
        self._autosync_errors: dict[str, str] = {}
        self._queue: dict | None = None
        self._queue_popup = None
        self._restoring = False
        self._theme_pending = False

        self._build_ui()

        # автосинхронизация папок, отмеченных значком на карточке
        self.autosync = autosync.AutoSync(worker, self)
        self.autosync.synced.connect(self._on_autosynced)
        self.autosync.failed.connect(self._on_autosync_failed)

        # перетаскивание файлов в любое место окна
        self.setAcceptDrops(True)
        self._drop_filter = DropFilter(self)
        from PySide6.QtWidgets import QApplication
        QApplication.instance().installEventFilter(self._drop_filter)

        worker.bridge.busy.connect(self._on_busy)
        worker.bridge.progress.connect(self._on_progress)
        worker.bridge.queue.connect(self._on_queue)
        self._msg_timer = QTimer(self)
        self._msg_timer.setSingleShot(True)
        self._msg_timer.timeout.connect(lambda: self.msg_label.setText(""))

        s = QSettings("TGVC", "TGVC")
        if s.value("geometry"):
            self.restoreGeometry(s.value("geometry"))
        self.open_last()

    def open_last(self):
        """Список проектов текущего аккаунта и последний открытый из них."""
        self.reload_projects()
        last = QSettings("TGVC", "TGVC").value("last_project")
        if last and last in config.known_projects():
            self.open_project(last)

    def _build_ui(self):
        """Всё содержимое окна. При смене темы собирается заново — в том же окне, без перезапуска."""
        central = QWidget()
        central.setObjectName("page")
        self.setCentralWidget(central)  # прежнее содержимое (если было) удаляется
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_sidebar())

        self.pages = QStackedWidget()
        self.pages.addWidget(self._build_projects_page())
        self.settings = SettingsPage(self.worker)
        self.settings.logout.connect(self._logout)
        self.settings.ttl_known.connect(self._ttl_known)
        self.settings.reconnect.connect(self.reconnect)
        self.settings.reset_requested.connect(self.reset_requested.emit)
        self.settings.restart_requested.connect(self.restart_requested.emit)
        self.settings.theme_changed.connect(self.theme_changed.emit)
        self.settings.projects_changed.connect(self.reload_projects)
        self.settings.view_changed.connect(lambda: self.browser.refresh_view())
        self.pages.addWidget(self.settings)
        self.stats = StatsPage()  # только для аккаунта администратора
        self.stats.access_lost.connect(self._admin_changed)
        self.pages.addWidget(self.stats)
        # загрузки и скачивания «Хранилища» — общая очередь с паузой и отменой (панель по клику внизу слева)
        self.transfers = TransferManager(self.worker, self)
        self.transfers.changed.connect(self._refresh_corner)
        self._transfers_popup = None
        self.storage = StoragePage(self.worker, transfers=self.transfers)
        self.storage.message.connect(self.show_message)
        self.pages.addWidget(self.storage)
        root.addWidget(self.pages, 1)
        self.drop_overlay = DropOverlay(central)
        self._drop_widget = None  # над какой зоной сейчас подложка
        self._sync_folder_tree()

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
        sub = _label(tr("Контроль версий в Telegram"), "muted")
        sub.setStyleSheet("font-size: 8.5pt;")
        tl.addWidget(sub)
        logo_row.addLayout(tl)
        logo_row.addStretch(1)
        sl.addLayout(logo_row)
        sl.addSpacing(10)
        sl.addWidget(_sep())
        sl.addSpacing(10)

        self.nav = QButtonGroup(side)
        # id кнопок не совпадают с порядком: «Хранилище» (4) добавлено позже, но стоит после «Избранного»
        for i, ic, text in ((0, "folder", tr("Проекты")), (1, "star", tr("Избранное")), (4, "cloud", tr("Хранилище")),
                            (2, "gear", tr("Настройки")), (3, "chart", tr("Статистика"))):
            b = QPushButton("  " + text)
            b.setObjectName("navButton")
            b.setIcon(icon(ic, theme.TEXT, 18))
            b.setIconSize(QSize(18, 18))
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            self.nav.addButton(b, i)
            sl.addWidget(b)
        self.nav.button(0).setChecked(True)
        self.nav.button(3).setVisible(admin_access.is_admin())
        self.nav.idClicked.connect(self._nav)

        # вышла новая версия — зелёная кнопка; клик скачивает, проверяет и ставит обновление
        self.update_info = None
        from .update_ui import update_button
        self.btn_update = update_button(self._start_update)  # стоит в самом низу панели — добавляется в конце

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
        self.account_state = _label("● " + tr("подключение…"), "muted")
        al.addWidget(self.account_name)
        al.addWidget(self.account_state)
        acc.addLayout(al)
        acc.addStretch(1)
        sl.addLayout(acc)

        # папки открытого проекта деревом — переход в любую папку одним кликом
        sl.addSpacing(10)
        sl.addWidget(_sep())
        sl.addSpacing(8)
        self.tree_title = _label(tr("Папки"), "sectionTitle")
        sl.addWidget(self.tree_title)
        self.folder_tree = FolderTree()
        self.folder_tree.setObjectName("folderTree")
        self.folder_tree.setHeaderHidden(True)
        self.folder_tree.setIndentation(14)
        self.folder_tree.setIconSize(QSize(16, 16))
        self.folder_tree.setUniformRowHeights(True)
        self.folder_tree.setAnimated(True)
        self.folder_tree.setExpandsOnDoubleClick(False)
        self.folder_tree.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.folder_tree.itemClicked.connect(self._tree_clicked)
        sl.addWidget(self.folder_tree, 1)
        self.tree_hint = _label(tr("Откройте проект — здесь появятся его папки."), "muted")
        self.tree_hint.setStyleSheet("font-size: 8.5pt;")
        sl.addWidget(self.tree_hint)
        self.tree_spacer = QWidget()
        sl.addWidget(self.tree_spacer, 1)
        self._tree_key = None

        # лёгкий рекламный баннер (скрыт у пользователей T-Hub Pro)
        self.ad = AdBanner()
        self.ad.pro_requested.connect(self.show_pro)
        self.ad.refresh_visibility()
        sl.addWidget(self.ad)
        sl.addSpacing(6)
        self.msg_label = _label("", "muted")
        self.msg_label.setWordWrap(True)
        sl.addWidget(self.msg_label)
        # полоса прогресса; во время отправки по клику — список оставшихся файлов
        self.upload_box = _ClickFrame()
        self.upload_box.setObjectName("uploadBox")
        self.upload_box.clicked.connect(self._show_queue)
        ub = QVBoxLayout(self.upload_box)
        ub.setContentsMargins(6, 4, 6, 6)
        ub.setSpacing(3)
        self.busy_label = _label("", "muted")
        self.busy_label.setWordWrap(True)
        ub.addWidget(self.busy_label)
        self.queue_label = _label("", "queueLink")
        self.queue_label.hide()
        ub.addWidget(self.queue_label)
        self.progress = QProgressBar()
        self.progress.setFixedHeight(6)
        self.progress.setTextVisible(False)
        self.progress.hide()
        ub.addWidget(self.progress)
        sl.addWidget(self.upload_box)
        # кнопка «Обновить до X» — в левом нижнем углу окна
        sl.addSpacing(6)
        sl.addWidget(self.btn_update)
        return side

    def toggle_theme(self):
        cfg = config.load_config()
        cfg["theme"] = "dark" if self.theme_switch.is_dark() else "light"
        config.save_config(cfg)
        telemetry.track("theme_switch", to=cfg["theme"])
        self.theme_changed.emit()

    def apply_theme(self):
        """Новая тема в том же окне: снимок старого вида плавно растворяется над новым."""
        if not self.worker.idle:  # во время операции окно не пересобираем — сменим сразу после
            if not self._theme_pending:
                self._theme_pending = True
                self.show_message(tr("Тема сменится, как только закончится текущая операция."))
            QTimer.singleShot(300, self.apply_theme)
            return
        self._theme_pending = False
        # не из обработчика нажатия: старое содержимое (с нажатой кнопкой) сейчас будет удалено
        QTimer.singleShot(0, self._apply_theme_now)

    def _apply_theme_now(self):
        import shiboken6
        from PySide6.QtWidgets import QApplication, QGraphicsOpacityEffect
        from PySide6.QtCore import QEasingCurve, QPropertyAnimation
        old_dark = theme.current == "dark"
        state = self.ui_state()
        shot = QLabel(self)
        shot.setPixmap(self.grab())
        shot.setGeometry(self.rect())
        shot.setAttribute(Qt.WA_TransparentForMouseEvents)
        shot.show()
        shot.raise_()
        if self._queue_popup is not None:
            self._queue_popup.close()
            self._queue_popup = None
        app = QApplication.instance()
        # глобальные фильтры событий (на Python) видят каждое из ~10 тыс. событий сборки окна —
        # на время пересборки снимаем их, это почти треть задержки
        filters = [f for f in (self._drop_filter, getattr(app, "_tgvc_window_filter", None),
                               getattr(app, "_tgvc_press", None)) if f is not None]
        for f in filters:
            app.removeEventFilter(f)
        self.setUpdatesEnabled(False)
        try:
            # сначала убрать старое содержимое: иначе новая таблица стилей перекрашивает тысячи
            # старых виджетов, которые тут же выбрасываются (это и была секундная задержка)
            old = self.takeCentralWidget()
            if old is not None:
                old.hide()
                shiboken6.delete(old)
            theme.apply(app)
            self._build_ui()
            self.restore_ui_state(state)
            theme.dark_titlebar(self)
        finally:
            for f in filters:
                app.installEventFilter(f)
            self.setUpdatesEnabled(True)
        if old_dark != (theme.current == "dark"):
            self.theme_switch.animate_from(old_dark)  # ручка доезжает уже в новом оформлении
        shot.raise_()
        eff = QGraphicsOpacityEffect(shot)
        shot.setGraphicsEffect(eff)
        anim = QPropertyAnimation(eff, b"opacity", shot)
        anim.setDuration(200)
        anim.setStartValue(1.0)
        anim.setEndValue(0.0)
        anim.setEasingCurve(QEasingCurve.InOutQuad)
        anim.finished.connect(shot.deleteLater)
        anim.start()

    def ui_state(self) -> dict:
        """Что сохранить при пересборке окна (смена темы)."""
        QSettings("TGVC", "TGVC").setValue("geometry", self.saveGeometry())
        b = self.browser
        return {"account": getattr(self, "_account", None), "page": self.pages.currentIndex(),
                "nav": self.nav.checkedId(), "favorites": self.favorites_mode, "cloud": self.cloud_projects,
                "current": self.current, "cwd": b.cwd if self.current else None,
                "snap": b.snap if self.current and b.root == self.current else None,
                "search": self.search.text(), "maximized": self.isMaximized(),
                "ad_dismissed": self.ad.dismissed, "msg": self.msg_label.text(), "kind": b.kind_filter,
                "storage": (self.storage.files, self.storage._loaded_at)}

    def restore_ui_state(self, st: dict):
        self._restoring = True
        try:
            self._startup_synced = True  # всё, что делается при запуске, уже сделано
            self.cloud_projects = st["cloud"]
            self.favorites_mode = st["favorites"]
            if st["search"]:
                self.search.blockSignals(True)
                self.search.setText(st["search"])
                self.search.blockSignals(False)
            if st["account"]:
                name, connected, username = st["account"]
                self.set_account(name, connected, username)
            if st["nav"] >= 0 and self.nav.button(st["nav"]):
                self.nav.button(st["nav"]).setChecked(True)
            if st.get("storage"):  # список хранилища — без повторного запроса в Telegram
                self.storage.files, self.storage._loaded_at = st["storage"]
                self.storage._render()
            self.pages.setCurrentIndex(st["page"])
            if self.pages.currentWidget() is self.stats:
                self.stats.load()
            self.ad.dismissed = st.get("ad_dismissed", False)
            self.ad.refresh_visibility()
            self.msg_label.setText(st.get("msg", ""))
            if st["current"] and Path(st["current"]).exists():
                self.open_project(st["current"])
                if st["snap"]:
                    self.browser._apply(st["snap"])  # содержимое сразу, без ожидания проверки папки
                if st["search"]:
                    self.browser.set_filter(st["search"])
                if st.get("kind", "all") != "all":
                    self.browser.kind_filter = st["kind"]
                    self.browser._build_view_menus()
                if st["cwd"]:
                    self.browser.navigate(st["cwd"], record=False)
            else:
                self.current = None
                self.content.setCurrentIndex(0)
                self.setWindowTitle(APP_NAME)
                self._sync_folder_tree()
                self.reload_projects()
        finally:
            self._restoring = False

    def set_account(self, name: str, connected: bool | None = True, username: str | None = None):
        self._account = (name, connected, username)
        self.account_name.setText(name or "Telegram")
        if connected is None:
            self.account_state.setText("● " + tr("вход не выполнен"))
            self.account_state.setStyleSheet(f"color: {theme.MUTED};")
        elif connected:
            self.account_state.setText("● " + tr("подключено"))
            self.account_state.setStyleSheet(f"color: {theme.GREEN};")
        else:
            self.account_state.setText("● " + tr("нет связи"))
            self.account_state.setStyleSheet(f"color: {theme.RED};")
        self.settings.set_account(name, connected, username)
        if connected is None and admin_access.is_admin():  # вышли из аккаунта — доступ к статистике убрать
            admin_access.clear()
            self._admin_changed()
        if connected and not self._restoring:
            self._check_admin()
            self.refresh_cloud()
            if not self._startup_synced and config.load_config().get("sync_on_startup", True):
                self._startup_synced = True
                self.worker.submit(lambda: startup_check(self.worker), self._on_startup_sync, lambda e: None,
                                   tr("Проверка обновлений в Telegram…"))

    def _on_startup_sync(self, found: list[dict]):
        """Проверка Telegram прошла: новые версии не скачиваются и окна не появляются — проекты с ними
        отмечаются точкой на карточке, скачивает пользователь сам (панель справа → «Скачать изменения»)."""
        if self.current:
            self.browser.refresh()  # панель справа покажет новые версии открытого проекта
        before = set(self._updates)
        self._refresh_update_marks(force=True)
        new = [p["name"] for p in found if p["path"] not in before]
        if new:
            self.show_message(tr("Новые версии в Telegram: {names} — проекты отмечены точкой. Откройте проект и "
                                 "нажмите «Скачать изменения» справа.", names=", ".join(new)), 15000)

    def _periodic_check(self):
        """Раз в несколько минут тихо проверить Telegram (если окно активно и ничего не делается)."""
        if (not config.load_config().get("sync_on_startup", True) or not self._startup_synced
                or not self.worker.idle or not self.isActiveWindow()):
            return
        self.worker.submit(lambda: startup_check(self.worker), self._on_startup_sync, lambda e: None, "")

    def _refresh_update_marks(self, force: bool = False):
        """Сколько новых версий из Telegram ждёт в каждом проекте (по уже скачанным описаниям — без сети)."""
        marks = {}
        for path in config.known_projects():
            n = pending_updates(path)
            if n:
                marks[path] = n
        if force or marks != self._updates:
            self._updates = marks
            self.reload_projects()

    def reconnect(self):
        def fn():
            self.worker.reset_remote()
            return self.worker.remote().me()

        self.worker.submit(fn, lambda me: self.set_account(me["name"], True, me.get("username")),
                           lambda e: (self.set_account(self.account_name.text(), False),
                                      self.show_message(friendly_error(e), 15000)),
                           tr("Переподключение к Telegram…"))

    def _ttl_known(self, days: int):
        """Telegram завершает входы слишком быстро — один раз подсказать, где это изменить."""
        if days >= 180 or config.load_config().get("ttl_notice") == days:
            return
        config.update_config({"ttl_notice": days})
        self.show_message(tr("Telegram завершает входы, которыми не пользовались {n} дн. Срок можно увеличить: "
                             "Настройки → Telegram.", n=days), 20000)

    def show_message(self, text: str, ms: int = 9000):
        self.msg_label.setText(tr_msg(text))
        self._msg_timer.start(ms)

    def _on_busy(self, busy: bool, label: str):
        if busy and label:
            self.busy_label.setText(label)
            self.progress.setRange(0, 0)
            self.progress.show()
        elif not busy:
            self.busy_label.setText("")
            self.progress.hide()
            self._on_queue(None)

    def _on_progress(self, label: str, cur: int, total: int):
        if total:
            self.progress.show()
            self.progress.setRange(0, 1000)
            self.progress.setValue(int(cur * 1000 / total))
            self.busy_label.setText(f"{tr_msg(label)}: {cur * 100 // total}%  ·  {cur / 1048576:.1f} / {total / 1048576:.1f} {tr('МБ')}")

    def show_pro(self):
        d = ProDialog(self)
        d.activated.connect(self.pro_changed)
        d.exec()

    def pro_changed(self):
        self.ad.refresh_visibility()
        self.settings.update_pro()

    def check_license(self):
        """Раз в 3 дня перепроверить ключ Pro (без сети ничего не меняется)."""
        if monetization.needs_revalidation():
            run_bg(monetization.revalidate, lambda _res, _err: self.pro_changed())

    def _on_queue(self, status: dict | None):
        """Очередь отправки из sync.push: «Файлы: 12 из 177 · осталось 165 ›»."""
        if status is not None and status["done"] >= status["total"]:
            status = None
        self._queue = status
        self._refresh_corner()
        if self._queue_popup is not None and self._queue_popup.isVisible():
            self._queue_popup.set_status(status)

    def _refresh_corner(self):
        """Блок внизу слева: строки очередей (отправка проекта, «Хранилище»); по щелчку — их список."""
        lines = []
        if self._queue is not None:
            lines.append(summary(self._queue))
        if self.transfers.has_open():
            lines.append(self.transfers.summary())
        clickable = bool(lines)
        self.upload_box.setProperty("clickable", clickable)
        self.upload_box.setCursor(Qt.PointingHandCursor if clickable else Qt.ArrowCursor)
        self.upload_box.setToolTip(tr("Показать очередь: пауза, продолжение, отмена") if clickable else "")
        self.upload_box.style().unpolish(self.upload_box)
        self.upload_box.style().polish(self.upload_box)
        if lines:
            self.queue_label.setText("\n".join(lines) + "  ›")
            self.queue_label.show()
        else:
            self.queue_label.hide()
        if self._transfers_popup is not None and self._transfers_popup.isVisible():
            self._transfers_popup.set_push(self._queue)

    def _show_queue(self):
        if self.transfers.items or self._queue is None:  # загрузки «Хранилища» (и строка отправки проекта)
            if not self.transfers.items and self._queue is None:
                return
            if self._transfers_popup is None:
                self._transfers_popup = TransfersPopup(self, self.transfers)
                self._transfers_popup.push_details.connect(self._show_push_queue)
            self._transfers_popup.set_push(self._queue)
            self._transfers_popup.show_above(self.upload_box)
            return
        self._show_push_queue()

    def _show_push_queue(self):
        if self._queue is None:
            return
        if self._queue_popup is None:
            self._queue_popup = UploadQueuePopup(self)
        self._queue_popup.set_status(self._queue)
        self._queue_popup.show_above(self.upload_box)

    def _sync_folder_tree(self):
        """Дерево папок слева повторяет открытый проект и подсвечивает текущую папку."""
        b = self.browser
        snap = b.snap if self.current and b.root == self.current else None
        has = snap is not None
        self.folder_tree.setVisible(has)
        self.tree_spacer.setVisible(not has)
        self.tree_hint.setVisible(not has)
        if not has:
            self.folder_tree.clear()
            self._tree_key = None
            return
        dirs: dict[str, int] = {}
        for f in b._visible_files():  # служебные папки скрыты вместе с «глазиком»
            parts = f.split("/")[:-1]
            for i in range(1, len(parts) + 1):
                d = "/".join(parts[:i])
                dirs[d] = dirs.get(d, 0) + 1
        key = (b.root, b.color, snap["name"], tuple(sorted(dirs.items())))
        if key != self._tree_key:
            self._tree_key = key
            expanded = {it.data(0, Qt.UserRole) for it in self._tree_items() if it.isExpanded()}
            self.folder_tree.clear()
            ic = icon("folder", b.color or theme.TEXT, 16)
            ic.addPixmap(ic.pixmap(16, 16), ic.Mode.Selected)  # выделенная папка не тускнеет
            root = QTreeWidgetItem([snap["name"]])
            root.setData(0, Qt.UserRole, "")
            root.setIcon(0, ic)
            root.setToolTip(0, files_word(len(b._visible_files())))
            self.folder_tree.addTopLevelItem(root)
            items = {"": root}
            for d in sorted(dirs, key=lambda x: [p.lower() for p in x.split("/")]):
                parent = items[d.rsplit("/", 1)[0] if "/" in d else ""]
                it = QTreeWidgetItem([d.rsplit("/", 1)[-1]])
                it.setData(0, Qt.UserRole, d)
                it.setIcon(0, ic)
                it.setToolTip(0, f"{d}  ·  {files_word(dirs[d])}")
                parent.addChild(it)
                items[d] = it
            root.setExpanded(True)
            for d in expanded:
                if d in items:
                    items[d].setExpanded(True)
        cur = next((it for it in self._tree_items() if it.data(0, Qt.UserRole) == b.cwd), None)
        if cur is not None and not b.filter:
            p = cur.parent()
            while p is not None:  # раскрыть путь до текущей папки
                p.setExpanded(True)
                p = p.parent()
            for it in self._tree_items():  # текущая папка — жирным
                f = it.font(0)
                if f.bold() != (it is cur):
                    f.setBold(it is cur)
                    it.setFont(0, f)
            self.folder_tree.blockSignals(True)
            self.folder_tree.setCurrentItem(cur)
            self.folder_tree.blockSignals(False)
            self.folder_tree.scrollToItem(cur)
        else:
            self.folder_tree.clearSelection()

    def _tree_items(self):
        out, stack = [], [self.folder_tree.topLevelItem(i) for i in range(self.folder_tree.topLevelItemCount())]
        while stack:
            it = stack.pop()
            out.append(it)
            stack.extend(it.child(i) for i in range(it.childCount()))
        return out

    def _tree_clicked(self, item, _col=0):
        rel = item.data(0, Qt.UserRole)
        if self.pages.currentIndex() != 0:  # со страницы настроек — назад к проекту
            self.nav.button(0).setChecked(True)
            self._nav(0)
        if self.browser.filter:
            self.search.clear()
        if rel != self.browser.cwd:
            self.browser.navigate(rel)
        if item.childCount() and rel:
            item.setExpanded(True)

    def _admin_changed(self):
        on = admin_access.is_admin()
        self.nav.button(3).setVisible(on)
        self.settings.update_admin()
        if not on and self.pages.currentWidget() is self.stats:
            self.nav.button(0).setChecked(True)
            self._nav(0)

    def _check_admin(self):
        """Вошли аккаунтом администратора? Тогда тихо подтвердить это через бота сервера и открыть
        «Статистику». Для остальных — одна проверка подсказки у себя, ID никуда не отправляется."""
        def got_me(me):
            tg_id, user = me.get("id"), me.get("username")
            if admin_access.token_for(tg_id, user):
                self._admin_changed()
                return
            if admin_access.is_admin():  # токен другого аккаунта (или сменился тег)
                admin_access.clear()
                self._admin_changed()
            run_bg(lambda: admin_access.matches(tg_id, user),
                   lambda ok, err: self._admin_login(tg_id, user) if ok and not err else None)

        self.worker.submit(lambda: self.worker.remote().me(), got_me, lambda e: None)

    def _admin_login(self, tg_id, user):
        """Сервер присылает код в чат с ботом → читаем его из Telegram, удаляем → получаем доступ."""
        import time as _time
        since = _time.time()

        def got_code(ch, code):
            if code:
                run_bg(lambda: admin_access.finish_login(ch["id"], code, tg_id, user),
                       lambda ok, e: self._admin_changed())

        def challenged(ch, err):
            if err or not ch:
                return
            self.worker.submit(lambda: admin_access.read_code(self.worker.remote(), ch["bot"], since),
                               lambda code: got_code(ch, code), lambda e: None)

        run_bg(admin_access.start_login, challenged)

    def _nav(self, i: int):
        if i == 2:
            self.pages.setCurrentIndex(1)
            return
        if i == 3:
            self.pages.setCurrentWidget(self.stats)
            self.stats.load()
            return
        if i == 4:
            self.pages.setCurrentWidget(self.storage)
            return
        self.pages.setCurrentIndex(0)
        self.favorites_mode = i == 1
        self.page_title.setText(tr("Избранное") if self.favorites_mode else tr("Проекты"))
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
        self.page_title = _label(tr("Проекты"), "title")
        head.addWidget(self.page_title)
        head.addStretch(1)
        self.search = QLineEdit()
        self.search.setObjectName("search")
        self.search.setPlaceholderText(tr("Поиск в {app}…", app=APP_NAME) + "            Ctrl+K")
        self.search.addAction(icon("search", theme.MUTED, 18), QLineEdit.LeadingPosition)
        self.search.setClearButtonEnabled(True)
        self.search.setFixedWidth(440)
        self.search.textChanged.connect(self._search)
        QShortcut(QKeySequence("Ctrl+K"), page, activated=lambda: (self.search.setFocus(), self.search.selectAll()))
        head.addWidget(self.search)
        head.addStretch(1)
        self.theme_switch = ThemeSwitch(theme.current == "dark")
        self.theme_switch.setToolTip(tr("Светлая / тёмная тема"))
        self.theme_switch.switched.connect(self.toggle_theme)
        head.addWidget(self.theme_switch, 0, Qt.AlignVCenter)
        head.addSpacing(4)
        b_new = QPushButton("  " + tr("Новый проект"))
        b_new.setObjectName("accent")
        b_new.setIcon(icon("plus", "#ffffff", 16))
        b_new.clicked.connect(self.new_project)
        head.addWidget(b_new)
        more = QToolButton()
        more.setObjectName("flat")
        more.setIcon(icon("more", theme.TEXT, 18))
        more.setPopupMode(QToolButton.InstantPopup)
        m = QMenu(more)
        m.addAction(tr("Открыть существующий проект…"), self.open_existing)
        m.addAction(tr("Обновить список из Telegram"), self.refresh_cloud)
        m.addSeparator()
        self.layout_actions = {}
        for key, text in (("top", "Проекты сверху"), ("side", "Проекты слева")):
            a = m.addAction(icon("layout_" + key, theme.TEXT, 16), tr(text), lambda k=key: self.set_projects_layout(k))
            a.setCheckable(True)
            self.layout_actions[key] = a
        m.addAction(tr("Сбросить размеры зон"), self.reset_projects_split)
        more.setMenu(m)
        self.btn_layout = QToolButton()
        self.btn_layout.setObjectName("flat")
        self.btn_layout.clicked.connect(
            lambda: self.set_projects_layout("side" if self.projects_layout == "top" else "top"))
        head.insertWidget(head.count() - 2, self.btn_layout)  # перед «Новый проект»
        head.insertSpacing(head.count() - 2, 4)
        head.addWidget(more)
        lay.addLayout(head)

        # зона проектов и зона открытого проекта; линию между ними можно тянуть,
        # а сами зоны ставить друг над другом или рядом — выбор и размеры запоминаются
        self.projects_pane = QWidget()
        pl = QVBoxLayout(self.projects_pane)
        pl.setContentsMargins(0, 0, 0, 0)
        pl.setSpacing(0)
        self.projects = CardView(auto_height=False)
        self.projects.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.projects.clicked.connect(self._project_clicked)
        self.projects.delegate.menu_requested.connect(self._project_menu)
        self.projects.delegate.sync_toggled.connect(
            lambda idx: self._toggle_autosync(idx.data(Qt.UserRole + 1)["path"]))
        pl.addWidget(self.projects, 1)
        self.no_projects = _label("", "muted")
        self.no_projects.setWordWrap(True)
        self.no_projects.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.no_projects.hide()
        pl.addWidget(self.no_projects, 1)
        self.proj_split = PaneSplitter(Qt.Vertical)
        self.proj_split.addWidget(self.projects_pane)
        self._split_save = QTimer(self)
        self._split_save.setSingleShot(True)
        self._split_save.setInterval(400)
        self._split_save.timeout.connect(self._save_projects_split)
        self.proj_split.splitterMoved.connect(lambda *_: self._split_save.start())

        self.content = QStackedWidget()
        empty = QWidget()
        el = QVBoxLayout(empty)
        el.addStretch(1)
        t = _label(tr("Выберите проект или создайте новый"), "title")
        t.setAlignment(Qt.AlignCenter)
        el.addWidget(t)
        d = _label(tr("Проект — это папка на компьютере, все версии которой хранятся в вашем «Избранном» Telegram."),
                   "muted")
        d.setAlignment(Qt.AlignCenter)
        el.addWidget(d)
        hint = _label(tr("Или просто перетащите файлы и папки в это окно."), "muted")
        hint.setAlignment(Qt.AlignCenter)
        el.addSpacing(6)
        el.addWidget(hint)
        el.addStretch(2)
        self.content.addWidget(empty)
        self.browser = ProjectBrowser(self.worker)
        self.browser.message.connect(self.show_message)
        self.browser.location_changed.connect(self._sync_folder_tree)
        self.browser.location_changed.connect(lambda: self._refresh_update_marks())  # скачали — точка гаснет
        self.browser.remove_requested.connect(self._forget)
        self.browser.missing.connect(self._project_missing)
        self.content.addWidget(self.browser)
        self.proj_split.addWidget(self.content)
        self.proj_split.setStretchFactor(0, 0)
        self.proj_split.setStretchFactor(1, 1)
        lay.addWidget(self.proj_split, 1)
        self.projects_layout = None
        self.set_projects_layout(config.load_config().get("projects_layout", "top"), save=False)
        return page

    # ---- расположение зон «Проекты» / открытый проект ---------------------------------------

    SPLIT_DEFAULT = {"top": 176, "side": 300}   # размер зоны проектов по умолчанию, px
    SPLIT_MIN = {"top": 110, "side": 220}

    def set_projects_layout(self, key: str, save: bool = True):
        key = key if key in ("top", "side") else "top"
        if key == self.projects_layout:
            return
        if self.projects_layout is not None:
            self._save_projects_split()
        self.projects_layout = key
        top = key == "top"
        self.proj_split.setOrientation(Qt.Vertical if top else Qt.Horizontal)
        for w in (self.projects_pane,):
            w.setMinimumSize(0, 0)
        if top:
            self.projects_pane.setMinimumHeight(self.SPLIT_MIN["top"])
            self.content.setMinimumSize(0, 220)
        else:
            self.projects_pane.setMinimumWidth(self.SPLIT_MIN["side"])
            self.content.setMinimumSize(600, 0)  # шапка проекта значками помещается от ~600 px
        for k, a in self.layout_actions.items():
            a.setChecked(k == key)
        other = "side" if top else "top"
        self.btn_layout.setIcon(icon("layout_" + other, theme.TEXT, 18))
        self.btn_layout.setToolTip(tr("Проекты слева") if top else tr("Проекты сверху"))
        size = config.load_config().get("projects_split", {}).get(key, self.SPLIT_DEFAULT[key])
        self._apply_split(size)
        if save:
            cfg = config.load_config()
            cfg["projects_layout"] = key
            config.save_config(cfg)
            telemetry.track("projects_layout", layout=key)

    def _apply_split(self, size: int):
        total = sum(self.proj_split.sizes()) or (900 if self.projects_layout == "top" else 1200)
        size = max(self.SPLIT_MIN[self.projects_layout], int(size))
        self.proj_split.setSizes([size, max(1, total - size)])
        self._pending_split = size  # окно ещё не показано — применить, когда появятся настоящие размеры

    def showEvent(self, e):
        super().showEvent(e)
        if getattr(self, "_pending_split", None):
            size, self._pending_split = self._pending_split, None
            QTimer.singleShot(0, lambda: self.proj_split.setSizes(
                [size, max(1, sum(self.proj_split.sizes()) - size)]))

    def _save_projects_split(self):
        if not self.projects_layout or not self.proj_split.isVisible():
            return
        cfg = config.load_config()
        sizes = dict(cfg.get("projects_split", {}))
        sizes[self.projects_layout] = self.proj_split.sizes()[0]
        cfg["projects_split"] = sizes
        config.save_config(cfg)

    def reset_projects_split(self):
        cfg = config.load_config()
        cfg.pop("projects_split", None)
        config.save_config(cfg)
        self.proj_split.setSizes([self.SPLIT_DEFAULT[self.projects_layout],
                                  max(1, sum(self.proj_split.sizes()) - self.SPLIT_DEFAULT[self.projects_layout])])

    def reload_projects(self):
        cfg = config.load_config()
        favs = set(cfg.get("favorites", []))
        auto = set(cfg.get("autosync", []))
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
            upd = self._updates.get(path, 0)
            tip = path + ("\n" + tr("В Telegram новые версии: {n} — откройте проект и нажмите «Скачать "
                                     "изменения» справа", n=upd) if upd else "")
            items.append({"kind": "project", "title": info["name"], "subtitle": sub, "path": path,
                          "color": project_color(path), "emblem": folder_style.emblem(path),
                          "favorite": path in favs, "accent_select": True,
                          "autosync": path in auto, "tooltip": tip, "updates": upd})
        if cfg.get("show_cloud", True) and not self.favorites_mode:
            for p in self.cloud_projects:
                if p["id"] in local_ids or (q and q not in p["name"].lower()):
                    continue
                items.append({"kind": "cloud", "title": p["name"], "subtitle": tr("в Telegram · не скачан"),
                              "project": p, "color": theme.FOLDER_COLORS[1], "accent_select": True,
                              "tooltip": tr("Проект есть в «Избранном», но не скачан на этот компьютер")})
        self.projects.set_items(items)
        for i, it in enumerate(items):
            if it.get("path") == self.current:
                self.projects.setCurrentIndex(self.projects.model_.index(i))
        self.projects.setVisible(bool(items))
        if not items:
            self.no_projects.setText(tr("Среди проектов ничего не найдено.") if q else
                                     tr("В избранном пока нет проектов — добавьте их через меню «⋯» на карточке.")
                                     if self.favorites_mode else
                                     tr("Проектов пока нет. Нажмите «Новый проект», чтобы начать."))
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
        if not it:  # клик мимо карточки (журнал показывал TypeError)
            return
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
            m.addAction(tr("Скачать проект…"), lambda: self._clone(it["project"]))
            m.addAction(tr("Скачать папку или файл…"), lambda: self._get_part(it["project"]))
        else:
            path = it["path"]
            m.addAction(tr("Открыть"), lambda: self.open_project(path))
            m.addAction(tr("Открыть в проводнике"), lambda: os.startfile(path))
            m.addAction(tr("Убрать из избранного") if it["favorite"] else tr("Добавить в избранное"),
                        lambda: self._toggle_favorite(path))
            a = m.addAction(icon("sync", theme.TEXT, 16), tr("Автосинхронизация с Telegram"),
                            lambda: self._toggle_autosync(path))
            a.setCheckable(True)
            a.setChecked(bool(it.get("autosync")))
            folder_style.add_menus(m, self, it.get("color"), it.get("emblem"),
                                   lambda c: self._set_color(path, c), lambda e: self._set_emblem(path, e))
            m.addSeparator()
            m.addAction(tr("Убрать из списка"), lambda: self._forget(path))
        m.exec(gpos)

    def _toggle_favorite(self, path):
        cfg = config.load_config()
        favs = cfg.get("favorites", [])
        cfg["favorites"] = [f for f in favs if f != path] if path in favs else favs + [path]
        config.save_config(cfg)
        self.reload_projects()

    def _toggle_autosync(self, path):
        on = not autosync.is_enabled(path)
        autosync.set_enabled(path, on)
        telemetry.track("autosync_toggle", on=on)
        self._autosync_errors.pop(path, None)
        self.reload_projects()
        name = project_info(path)["name"]
        self.show_message(tr("Автосинхронизация «{name}» включена: изменения в папке будут сами сохраняться "
                             "и отправляться в Telegram.", name=name) if on else
                          tr("Автосинхронизация «{name}» выключена.", name=name))
        if on:
            QTimer.singleShot(300, self.autosync.tick)

    def _on_autosynced(self, path, text):
        self._autosync_errors.pop(path, None)
        telemetry.track("autosync_run")
        self.show_message(text)
        if path == self.current:
            self.browser.refresh()
        self.reload_projects()

    def _on_autosync_failed(self, path, text):
        if self._autosync_errors.get(path) == text:
            return  # одна и та же ошибка — не повторяем каждую минуту
        self._autosync_errors[path] = text
        telemetry.track("error", type="AutoSync", where="autosync")
        self.show_message(tr("Автосинхронизация «{name}»: {error}", name=project_info(path)["name"], error=text), 15000)

    def _set_color(self, path, color):
        cfg = config.load_config()
        cfg.setdefault("project_colors", {})[path] = color
        config.save_config(cfg)
        self.reload_projects()
        if path == self.current:
            self.browser.color = color
            self.browser.update_header_icon()

    def _set_emblem(self, path, emblem):
        folder_style.update(path, emblem=emblem)
        self.reload_projects()
        if path == self.current:
            self.browser.update_header_icon()

    def _project_missing(self, path: str):
        name = project_info(path)["name"] if Path(path, DIRNAME, "config.json").is_file() else Path(path).name
        r = dialogs.question(self, tr("Папка не найдена"),
                             tr("Папки проекта «{name}» больше нет на компьютере — её удалили или переместили:\n{path}"
                                "\n\nУбрать проект из списка? Данные в Telegram останутся, проект можно "
                                "будет скачать заново.", name=name, path=path))
        if r == QMessageBox.Yes:
            self._forget(path, confirm=False)

    def _forget(self, path, confirm: bool = True):
        if confirm:
            r = dialogs.question(self, tr("Убрать из списка"),
                                 tr("Убрать проект из списка? Папка на компьютере и данные в Telegram останутся."))
            if r != QMessageBox.Yes:
                return
        config.forget_project(path)
        autosync.set_enabled(path, False)
        if path == self.current:
            self.current = None
            self.content.setCurrentIndex(0)
            self.setWindowTitle(APP_NAME)
            self._sync_folder_tree()
        self.reload_projects()

    # ---- создание / открытие / скачивание -------------------------------------------------------

    def new_project(self):
        folder = QFileDialog.getExistingDirectory(self, tr("Папка проекта (существующая или новая пустая)"),
                                                  default_projects_dir())
        if not folder:
            return
        if (Path(folder) / DIRNAME).exists():
            if self._foreign(folder):
                return
            config.remember_project(folder)
            self.open_project(folder)
            return
        name, ok = dialogs.get_text(self, tr("Новый проект"), tr("Название проекта:"), text=Path(folder).name)
        if not ok or not name.strip():
            return
        try:
            Repo.create(Path(folder), name.strip())
        except Exception as e:  # noqa: BLE001
            dialogs.warning(self, tr("Ошибка"), friendly_error(e))
            return
        config.remember_project(folder)
        telemetry.track("project_create")
        self.open_project(folder)
        self.show_message(tr("Проект создан. Загрузите файлы или сохраните первую версию."))

    def _foreign(self, folder) -> bool:
        """Проект другого аккаунта Telegram: сказать об этом и не открывать."""
        if not accounts.is_foreign(folder):
            return False
        dialogs.information(self, APP_NAME, tr("Этот проект принадлежит другому аккаунту Telegram. Чтобы открыть его, "
                                               "войдите в тот аккаунт."))
        return True

    def open_existing(self):
        folder = QFileDialog.getExistingDirectory(self, tr("Папка проекта"), default_projects_dir())
        if not folder:
            return
        try:
            repo = Repo.find(Path(folder))
        except Exception as e:  # noqa: BLE001
            dialogs.warning(self, APP_NAME, friendly_error(e))
            return
        if self._foreign(repo.root):
            return
        config.remember_project(repo.root)
        self.open_project(str(repo.root))

    def _clone(self, p: dict):
        parent = QFileDialog.getExistingDirectory(self, tr("Куда скачать проект «{name}»?", name=p['name']),
                                                  default_projects_dir())
        if not parent:
            return
        dest = Path(parent) / p["name"]
        if dest.exists() and any(dest.iterdir()):
            dialogs.warning(self, APP_NAME, tr("Папка {path} уже существует и не пуста.", path=dest))
            return

        def fn():
            r, c = self.worker.remote_and_key()
            return str(sync.clone(r, c, p["id"], dest, log=lambda *_: None).root)

        def ok(path):
            config.remember_project(path)
            self.open_project(path)
            self.show_message(tr("Проект скачан в {path}", path=path))

        self.worker.submit(fn, ok, lambda e: dialogs.warning(self, tr("Ошибка"), friendly_error(e)),
                           tr("Скачивание «{name}»…", name=p['name']))

    def _get_part(self, p: dict):
        path, ok = dialogs.get_text(self, tr("Скачать часть проекта"),
                                    tr("Путь внутри проекта (например src/app или README.md).") + "\n"
                                    + tr("Пусто — весь проект без истории:"))
        if not ok:
            return
        dest = QFileDialog.getExistingDirectory(self, tr("Куда сохранить?"), default_projects_dir())
        if not dest:
            return

        def fn():
            r, c = self.worker.remote_and_key()
            return sync.get(r, c, p["id"], path.strip(), Path(dest), log=lambda *_: None)

        def ok_(n):
            self.show_message(tr("Скачано файлов: {n}", n=n))
            os.startfile(dest)

        self.worker.submit(fn, ok_, lambda e: dialogs.warning(self, tr("Ошибка"), friendly_error(e)), tr("Скачивание…"))

    # ---- перетаскивание файлов ----------------------------------------------------------------

    def drop_zones(self) -> list[tuple[QWidget, str]]:
        """Зоны, куда можно бросить файлы на текущей странице, и что с ними будет:
        storage — в «Хранилище», project — в открытый проект, new — новый проект (или в существующий)."""
        page = self.pages.currentWidget()
        if page is self.storage:
            return [(self.storage.drop_area(), "storage")]
        if page is self.pages.widget(0):
            strip = self.projects_pane
            if self.current and self.content.currentWidget() is self.browser:
                return [(strip, "new"), (self.browser.scroll, "project")]
            return [(strip, "new"), (self.content, "new")]
        return [(self.pages, "project" if self.current else "new")]  # «Настройки» и т. п.

    def drop_area(self) -> QWidget:
        """Главная зона страницы (для открытого проекта — его файлы)."""
        return self.drop_zones()[-1][0]

    def drop_zone(self, global_pos):
        """(виджет, вид) зоны под курсором или None — тогда бросить нельзя."""
        for w, kind in self.drop_zones():
            if w.isVisible() and w.rect().contains(w.mapFromGlobal(global_pos)):
                return w, kind
        return None

    def in_drop_area(self, global_pos) -> bool:
        return self.drop_zone(global_pos) is not None

    def _zone_rect(self, w: QWidget) -> QRect:
        return QRect(w.mapTo(self.centralWidget(), QPoint(0, 0)), w.size())

    def _drop_rect(self):
        return self._zone_rect(self._drop_widget or self.drop_area())

    def show_drop_overlay(self, zone=None):
        w, kind = zone or self.drop_zones()[-1]
        if self.drop_overlay.isVisible() and self._drop_widget is w:
            return
        self._drop_widget = w
        rect = self._zone_rect(w)
        if kind == "storage":
            self.drop_overlay.show_text(
                tr("Отпустите, чтобы загрузить в хранилище"),
                tr("Файлы сохранятся в вашем «Избранном» Telegram и будут доступны в T-Hub на любом вашем "
                   "компьютере."), rect)
        elif kind == "project":
            self.drop_overlay.show_text(
                tr("Отпустите, чтобы загрузить"),
                tr("Копии файлов попадут в «{place}» и сохранятся как новая версия. "
                   "Дальше T-Hub отслеживает именно эти копии.", place=self.browser.drop_target()), rect)
        elif self.current:
            self.drop_overlay.show_text(
                tr("Отпустите, чтобы создать проект"),
                tr("Папка или файлы станут новым проектом — T-Hub спросит, как его назвать."), rect)
        else:
            self.drop_overlay.show_text(
                tr("Отпустите, чтобы создать проект"),
                tr("Проект не открыт — файлы можно сделать новым проектом или добавить в существующий."), rect)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.drop_overlay.isVisible():
            self.drop_overlay.setGeometry(self._drop_rect())

    def _show_projects_page(self):
        if self.pages.currentIndex() != 0:
            self.pages.setCurrentIndex(0)
            self.nav.button(1 if self.favorites_mode else 0).setChecked(True)

    def handle_drop(self, paths: list[str], kind: str | None = None):
        self.raise_()
        self.activateWindow()
        if kind is None:  # как раньше: по открытой странице
            kind = "storage" if self.pages.currentWidget() is self.storage else "project" if self.current else "new"
        if kind == "storage":  # открыто «Хранилище» — файлы идут туда
            self.storage.upload_paths(paths)
            return
        if kind == "project" and self.current:  # открыт проект — загружаем в текущую папку
            self._show_projects_page()
            self.browser.upload(paths)
            return
        self._show_projects_page()
        if len(paths) == 1 and (Path(paths[0]) / DIRNAME).is_dir():  # перетащили сам проект T-Hub
            if self._foreign(paths[0]):
                return
            config.remember_project(paths[0])
            self._show_projects_page()
            self.open_project(paths[0])
            return
        choice = self._ask_drop_target(paths)
        if choice == "track":
            self._track_in_place(paths[0])
        elif choice == "create":
            self._project_from_drop(paths)
        elif choice == "add":
            self._add_drop_to_project(paths)

    def _ask_drop_target(self, paths: list[str]):
        single_dir = len(paths) == 1 and Path(paths[0]).is_dir() and _trackable(paths[0])
        d = dialogs.StyledDialog(self, tr("Куда загрузить файлы?"), "upload",
                                 tr("Создайте из этих файлов новый проект или добавьте их в существующий.")
                                 if self.current else
                                 tr("Сейчас не открыт ни один проект. Создайте из этих файлов новый проект "
                                    "или добавьте их в существующий."))
        if single_dir:
            d.setMaximumWidth(820)  # четыре кнопки не помещаются в стандартную ширину
            d.add_text(tr("«Отслеживать папку» — T-Hub будет следить за изменениями прямо в этой папке, "
                          "как GitHub Desktop. «Скопировать в проект» — создаст отдельную копию."))
        names = "\n".join("• " + Path(p).name + ("/" if Path(p).is_dir() else "") for p in paths[:8])
        if len(paths) > 8:
            names += "\n" + tr(" и ещё {n}", n=len(paths) - 8).strip()
        d.add_text(names)
        d.add_button(tr("Отмена"), None)
        if config.known_projects():
            d.add_button(tr("Добавить в проект…"), "add")
        if single_dir:
            d.add_button(tr("Скопировать в проект"), "create")
            d.add_button(tr("Отслеживать папку"), "track", "accent").setFocus()
        else:
            d.add_button(tr("Создать проект"), "create", "accent").setFocus()
        d.exec()
        return d.result_value

    def _project_from_drop(self, paths: list[str]):
        single_dir = len(paths) == 1 and Path(paths[0]).is_dir()
        default = (Path(paths[0]).name if single_dir else
                   Path(paths[0]).stem if len(paths) == 1 else tr("Новый проект"))
        name, ok = dialogs.get_text(self, tr("Новый проект"), tr("Название проекта:"), text=default)
        if not ok or not name.strip():
            return
        name = name.strip()
        base = Path(default_projects_dir())
        dest, i = base / safe_folder_name(name), 2
        while dest.exists() and any(dest.iterdir()):
            dest = base / f"{safe_folder_name(name)} ({i})"
            i += 1
        push = auto_push()
        skip = shutil.ignore_patterns(DIRNAME)

        def fn():
            repo = Repo.create(dest, name)
            for p in paths:
                src = Path(p)
                if single_dir:  # содержимое папки становится проектом
                    shutil.copytree(src, dest, dirs_exist_ok=True, ignore=skip)
                elif src.is_dir():
                    shutil.copytree(src, dest / src.name, dirs_exist_ok=True, ignore=skip)
                else:
                    shutil.copy2(src, dest / src.name)
            repo = Repo(dest)
            cid = repo.commit(tr("Первая версия"))
            sent = ""
            if cid and push and repo.branch:
                try:
                    r, c = self.worker.remote_and_key()
                    sync.push(repo, r, c, log=lambda *_: None)
                    sent = "ok"
                except Exception as e:  # noqa: BLE001 — проект уже создан, сообщаем об ошибке отправки
                    sent = friendly_error(e)
            return str(dest), sent

        def ok_(res):
            path, sent = res
            config.remember_project(path)
            self._show_projects_page()
            self.open_project(path)
            msg = tr("Проект «{name}» создан в {path}", name=name, path=Path(path).parent.name or path)
            if sent == "ok":
                msg += " " + tr("и отправлен в Telegram.")
            elif sent:
                msg += " " + tr("Отправить в Telegram не удалось: {error}", error=sent)
            self.show_message(msg, 12000)

        self.worker.submit(fn, ok_, lambda e: dialogs.warning(self, tr("Ошибка"), friendly_error(e)),
                           tr("Создание проекта…"))

    def _track_in_place(self, folder: str):
        """Сделать перетащенную папку проектом прямо на месте: дальше изменения в ней видны сразу."""
        name, ok = dialogs.get_text(self, tr("Новый проект"), tr("Название проекта:"), text=Path(folder).name)
        if not ok or not name.strip():
            return
        name, push = name.strip(), auto_push()

        def fn():
            Repo.create(Path(folder), name)
            repo = Repo(Path(folder))
            cid = repo.commit(tr("Первая версия"))
            sent = ""
            if cid and push and repo.branch:
                try:
                    r, c = self.worker.remote_and_key()
                    sync.push(repo, r, c, log=lambda *_: None)
                    sent = "ok"
                except Exception as e:  # noqa: BLE001
                    sent = friendly_error(e)
            return str(Path(folder).resolve()), sent

        def ok_(res):
            path, sent = res
            config.remember_project(path)
            self._show_projects_page()
            self.open_project(path)
            msg = tr("Папка «{name}» теперь отслеживается.", name=Path(path).name)
            if sent == "ok":
                msg += " " + tr("Первая версия отправлена в Telegram.")
            elif sent:
                msg += " " + tr("Отправить в Telegram не удалось: {error}", error=sent)
            self.show_message(msg, 12000)

        self.worker.submit(fn, ok_, lambda e: dialogs.warning(self, tr("Ошибка"), friendly_error(e)),
                           tr("Создание проекта…"))

    def _add_drop_to_project(self, paths: list[str]):
        projects = [(project_info(p)["name"], p) for p in config.known_projects()]
        name, ok = dialogs.get_item(self, tr("Добавить в проект"), tr("Проект:"), [n for n, _ in projects], 0, False)
        if not ok:
            return
        path = next(p for n, p in projects if n == name)
        self._show_projects_page()
        self.open_project(path)
        self.browser.upload(paths)

    # ---- прочее --------------------------------------------------------------------------------

    def _logout(self):
        r = dialogs.question(self, tr("Выход"), tr("Выйти из аккаунта Telegram на этом компьютере?") + "\n"
                             + tr("Проекты на компьютере и данные в «Избранном» останутся."))
        if r == QMessageBox.Yes:
            self.logout_requested.emit()

    def set_update(self, info: dict):
        """Сервер сообщил о новой версии — показать зелёную кнопку «Обновить до X»."""
        self.update_info = info
        from .update_ui import show_on_button
        show_on_button(self.btn_update, info)

    def _start_update(self):
        if self.update_info:
            from .update_ui import start_update
            start_update(self, self.update_info, self.worker)

    def closeEvent(self, e):
        QSettings("TGVC", "TGVC").setValue("geometry", self.saveGeometry())
        super().closeEvent(e)
