"""Страница настроек: Telegram, синхронизация, проекты, оформление, о программе, данные."""

import os
import shutil
from pathlib import Path

from PySide6.QtCore import QEasingCurve, QRectF, QSize, Qt, QUrl, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QDesktopServices, QPainter
from PySide6.QtWidgets import (QAbstractButton, QButtonGroup, QComboBox, QFileDialog, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QVBoxLayout, QWidget)

from .. import __version__, config, i18n
from ..i18n import plural, tr
from . import dialogs, theme
from .common import APP_NAME, friendly_error, human_size
from .painting import icon

REPO_URL = "https://github.com/mcmcmax437/T-Hub"
LINKS = (("book", tr("Документация"), REPO_URL + "#readme"),
         ("github", "GitHub", REPO_URL),
         ("shield", tr("Политика конфиденциальности"), REPO_URL + "/blob/main/PRIVACY.md"),
         ("warn", tr("Сообщить о проблеме"), "action:report"))  # окно отчёта → разработчику в Telegram

SORTS = (("recent", tr("Недавно открытые")), ("name", tr("По названию")), ("modified", tr("По дате изменения")))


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
        self.setProperty("noRipple", True)
        self._pos = 1.0 if checked else 0.0  # 0 — выкл, 1 — вкл; анимируется при переключении
        self._press = 0.0                    # «сплющивание» ручки, пока кнопка зажата
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(220)
        self._anim.setEasingCurve(QEasingCurve.OutBack)
        self._anim.valueChanged.connect(self._set_pos)
        self.toggled.connect(self._animate)
        self.pressed.connect(lambda: self._set_press(1.0))
        self.released.connect(lambda: self._set_press(0.0))

    def _set_pos(self, v):
        self._pos = float(v)
        self.update()

    def _set_press(self, v):
        self._press = v
        self.update()

    def _animate(self, on: bool):
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if on else 0.0)
        self._anim.start()

    def sizeHint(self):
        return QSize(42, 24)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = max(0.0, min(1.0, self._pos))
        off, on_c = QColor(theme.INPUT), QColor(theme.ACCENT)
        track = QColor(int(off.red() + (on_c.red() - off.red()) * t), int(off.green() + (on_c.green() - off.green()) * t),
                       int(off.blue() + (on_c.blue() - off.blue()) * t))
        border = QColor(theme.BORDER_HOVER)
        border.setAlphaF(1 - t)
        p.setPen(border)
        p.setBrush(track)
        p.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 12, 12)
        p.setPen(Qt.NoPen)
        knob_off, knob_on = QColor(theme.MUTED), QColor("#ffffff")
        p.setBrush(QColor(int(knob_off.red() + (knob_on.red() - knob_off.red()) * t),
                          int(knob_off.green() + (knob_on.green() - knob_off.green()) * t),
                          int(knob_off.blue() + (knob_on.blue() - knob_off.blue()) * t)))
        d = self.height() - 8
        w = d + 6 * self._press                       # зажатая ручка вытягивается
        x = 4 + (self.width() - w - 8) * self._pos
        p.drawRoundedRect(QRectF(x, 4, w, d), d / 2, d / 2)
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
    ttl_known = Signal(int)          # срок неактивного входа в Telegram, дней
    theme_changed = Signal()         # тема выбрана — окно перекрашивается сразу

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
        head.addWidget(_label(tr("Настройки"), "title"))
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
        left.addWidget(self._security_card())
        left.addWidget(self._sync_card())
        left.addWidget(self._projects_card())
        left.addWidget(self._appearance_card())
        left.addStretch(1)
        right.addWidget(self._pro_card())
        right.addWidget(self._about_card())
        right.addWidget(self._privacy_card())
        right.addWidget(self._data_card())
        right.addStretch(1)

    # ---- Telegram ---------------------------------------------------------------------

    def _telegram_card(self) -> Card:
        c = Card("send", "Telegram", tr("Подключение к аккаунту, в «Избранном» которого хранятся проекты"))
        box = QFrame()
        box.setObjectName("insetBox")
        bl = QHBoxLayout(box)
        bl.setContentsMargins(14, 8, 8, 8)
        self.dot = QLabel("●")
        bl.addWidget(self.dot)
        self.account = QLabel(tr("Подключение…"))
        bl.addWidget(self.account, 1)
        self.btn_reconnect = QPushButton("  " + tr("Переподключить"))
        self.btn_reconnect.setIcon(icon("sync", theme.TEXT, 16))
        self.btn_reconnect.clicked.connect(self._reconnect)
        bl.addWidget(self.btn_reconnect)
        c.rows.setContentsMargins(52, 12, 0, 4)
        c.add(box)
        self.ttl = QComboBox()
        self.ttl.setMinimumWidth(130)
        self.ttl.setEnabled(False)
        self.ttl.activated.connect(self._ttl_chosen)
        c.row(tr("Завершать неактивные входы через"), self.ttl,
              tr("Если столько не открывать T-Hub, Telegram попросит войти заново. Это настройка Telegram: "
                 "она действует на все ваши устройства"), sep=False)
        out = QPushButton(tr("Выйти из аккаунта"))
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
            self.account.setText(tr("Подключено как {name}", name=f"<b>{who}</b>"))
            self.dot.setStyleSheet(f"color: {theme.GREEN};")
        elif connected is None:
            self.account.setText(tr("Вход не выполнен"))
            self.dot.setStyleSheet(f"color: {theme.MUTED};")
        else:
            self.account.setText(tr("Нет связи с Telegram"))
            self.dot.setStyleSheet(f"color: {theme.RED};")
        self.btn_reconnect.setEnabled(True)
        self.ttl.setEnabled(False)
        if connected:
            self.worker.submit(lambda: self.worker.remote().login_ttl(), self._show_ttl, lambda e: None)

    def _show_ttl(self, days: int | None):
        """Срок из Telegram; None — хранилище без входа (локальная папка)."""
        self.ttl.clear()
        if not days:
            return
        names = {7: tr("1 неделю"), 30: tr("1 месяц"), 90: tr("3 месяца"), 180: tr("6 месяцев"), 365: tr("1 год")}
        for d in sorted({*names, days}):
            self.ttl.addItem(names.get(d) or tr("{n} дн.", n=d), d)
        self.ttl.setCurrentIndex(self.ttl.findData(days))
        self.ttl.setEnabled(True)
        self.ttl_known.emit(days)

    def _ttl_chosen(self, _=None):
        days = self.ttl.currentData()
        self.ttl.setEnabled(False)

        def err(e):
            dialogs.warning(self, tr("Ошибка"), friendly_error(e))
            self.worker.submit(lambda: self.worker.remote().login_ttl(), self._show_ttl, lambda e: None)

        self.worker.submit(lambda: self.worker.remote().set_login_ttl(days), self._show_ttl, err)

    def _reconnect(self):
        self.btn_reconnect.setEnabled(False)
        self.account.setText(tr("Переподключение…"))
        self.dot.setStyleSheet(f"color: {theme.YELLOW};")
        self.reconnect.emit()

    # ---- шифрование -----------------------------------------------------------------------

    def _security_card(self) -> Card:
        from ..keys import encryption_on
        c = Card("shield", tr("Шифрование"), tr("Как файлы хранятся в «Избранном»"))
        self.encrypt = Switch(encryption_on())
        self.encrypt.toggled.connect(self._encryption_toggled)
        c.row(tr("Шифровать новые проекты"), self.encrypt,
              tr("Выключите, чтобы файлы были видны в «Избранном» как обычные документы. "
                 "Уже отправленные проекты сохраняют свой режим."), sep=False)
        return c

    def _encryption_toggled(self, on: bool):
        from . import encryption
        ok = encryption.enable(self.window(), self.worker) if on else encryption.disable(self.window())
        if not ok:  # отменили — вернуть переключатель
            self.encrypt.blockSignals(True)
            self.encrypt.setChecked(not on)
            self.encrypt.blockSignals(False)
            self.encrypt._set_pos(0.0 if on else 1.0)

    # ---- синхронизация ------------------------------------------------------------------

    def _sync_card(self) -> Card:
        c = Card("sync", tr("Синхронизация"), tr("Как проекты обмениваются версиями с Telegram"))
        self.auto_push = Switch(setting("auto_push", True))
        self.auto_push.toggled.connect(lambda v: set_setting("auto_push", v))
        c.row(tr("Автоотправка"), self.auto_push,
              tr("Сразу отправлять в Telegram после сохранения версии и загрузки файлов"), sep=False)
        self.sync_startup = Switch(setting("sync_on_startup", True))
        self.sync_startup.toggled.connect(lambda v: set_setting("sync_on_startup", v))
        c.row(tr("Проверять новые версии"), self.sync_startup,
              tr("При запуске и раз в 5 минут проверять Telegram и отмечать проекты с новыми версиями "
                 "(скачиваете вы сами — в панели справа)"))
        self.show_cloud = Switch(setting("show_cloud", True))
        self.show_cloud.toggled.connect(lambda v: (set_setting("show_cloud", v), self.projects_changed.emit()))
        c.row(tr("Проекты из Telegram"), self.show_cloud,
              tr("Показывать в списке проекты, которых ещё нет на этом компьютере"))
        return c

    # ---- проекты --------------------------------------------------------------------------

    def _projects_card(self) -> Card:
        c = Card("folder", tr("Проекты"), tr("Поведение по умолчанию и порядок"))
        self.dir_btn = QPushButton()
        self.dir_btn.setIcon(icon("folder", theme.TEXT, 16))
        self.dir_btn.setMaximumWidth(220)
        self.dir_btn.clicked.connect(self._choose_dir)
        self._show_dir()
        c.row(tr("Папка для проектов"), self.dir_btn, tr("Сюда по умолчанию создаются и скачиваются проекты"), sep=False)
        self.sort = QComboBox()
        for key, text in SORTS:
            self.sort.addItem(text, key)
        self.sort.setCurrentIndex(max(0, [k for k, _ in SORTS].index(setting("project_sort", "recent"))
                                      if setting("project_sort", "recent") in dict(SORTS) else 0))
        self.sort.setMinimumWidth(200)
        self.sort.currentIndexChanged.connect(
            lambda _: (set_setting("project_sort", self.sort.currentData()), self.projects_changed.emit()))
        c.row(tr("Сортировка проектов"), self.sort)
        self.show_ext = Switch(setting("show_extensions", True))
        self.show_ext.toggled.connect(lambda v: (set_setting("show_extensions", v), self.view_changed.emit()))
        c.row(tr("Показывать расширения файлов"), self.show_ext, tr("Например «отчёт.pdf» вместо «отчёт»"))
        self.author = QLineEdit(setting("author", ""))
        self.author.setMinimumWidth(200)
        self.author.setPlaceholderText(tr("Имя в истории версий"))
        self.author.editingFinished.connect(
            lambda: self.author.text().strip() and set_setting("author", self.author.text().strip()))
        c.row(tr("Автор версий"), self.author, tr("Это имя видно в истории версий"))
        return c

    def _show_dir(self):
        d = default_projects_dir()
        self.dir_btn.setText("  " + (Path(d).name or d))
        self.dir_btn.setToolTip(d)

    def _choose_dir(self):
        d = QFileDialog.getExistingDirectory(self, tr("Папка для проектов"), default_projects_dir())
        if d:
            set_setting("projects_dir", d)
            self._show_dir()
            self.projects_changed.emit()

    # ---- оформление -----------------------------------------------------------------------

    def _appearance_card(self) -> Card:
        c = Card("palette", tr("Оформление"), tr("Внешний вид и язык приложения"))
        seg = QFrame()
        seg.setObjectName("segment")
        sl = QHBoxLayout(seg)
        sl.setContentsMargins(3, 3, 3, 3)
        sl.setSpacing(2)
        self.theme_group = QButtonGroup(self)
        cur = setting("theme", "system")
        for key, text in (("system", tr("Системная")), ("light", tr("Светлая")), ("dark", tr("Тёмная"))):
            b = QPushButton(text)
            b.setObjectName("segmentButton")
            b.setCheckable(True)
            b.setChecked(key == cur)
            b.setProperty("key", key)
            b.setCursor(Qt.PointingHandCursor)
            self.theme_group.addButton(b)
            sl.addWidget(b)
        self.theme_group.buttonClicked.connect(self._theme_clicked)
        c.row(tr("Тема"), seg, sep=False)
        self.language = QComboBox()
        self.language.setMinimumWidth(200)
        self.language.addItem(icon("globe", theme.TEXT, 16), tr("Язык системы"), "system")
        for code, name in i18n.LANGS.items():
            self.language.addItem(icon("globe", theme.TEXT, 16), name, code)
        self.language.setCurrentIndex(max(0, self.language.findData(setting("language", "system"))))
        self.language.currentIndexChanged.connect(self._language_changed)
        c.row(tr("Язык"), self.language, "English · Русский · Українська · Polski")
        self.restart_row = QFrame()
        rl = QHBoxLayout(self.restart_row)
        rl.setContentsMargins(0, 0, 0, 6)
        rl.addWidget(_label(tr("Изменения применятся после перезапуска."), "muted"), 1)
        rb = QPushButton(tr("Перезапустить"))
        rb.setObjectName("accent")
        rb.clicked.connect(self.restart_requested.emit)
        rl.addWidget(rb)
        self.restart_row.hide()
        c.add(self.restart_row)
        return c

    def _theme_clicked(self, b):
        set_setting("theme", b.property("key"))
        if theme.resolve() != theme.current:
            self.theme_changed.emit()

    def _language_changed(self, _=None):
        set_setting("language", self.language.currentData())
        self._update_restart_row()

    def _update_restart_row(self):
        self.restart_row.setVisible(i18n.resolve() != i18n.current)  # тема меняется без перезапуска

    # ---- о программе ----------------------------------------------------------------------

    # ---- T-Hub Pro ------------------------------------------------------------------------------

    def _pro_card(self) -> Card:
        c = Card("star", "T-Hub Pro", tr("Без рекламы — подписка или разовая покупка"))
        c.rows.setContentsMargins(52, 10, 0, 4)
        self.pro_status = _label("", "muted")
        c.add(self.pro_status)
        r = QHBoxLayout()
        r.setContentsMargins(0, 8, 0, 4)
        self.btn_pro = QPushButton()
        self.btn_pro.clicked.connect(lambda: self.window().show_pro())
        r.addWidget(self.btn_pro)
        r.addSpacing(12)
        self.btn_unlink = QPushButton(tr("Отвязать от компьютера"))
        self.btn_unlink.setObjectName("dangerLink")
        self.btn_unlink.setCursor(Qt.PointingHandCursor)
        self.btn_unlink.clicked.connect(self._unlink_pro)
        r.addWidget(self.btn_unlink)
        r.addStretch(1)
        c.rows.addLayout(r)
        self.update_pro()
        return c

    def update_pro(self):
        from .. import monetization as mz
        lic = mz.load_license()
        pro = mz.is_pro(lic)
        if pro and lic.get("expires_at"):
            from datetime import datetime
            text = tr("Pro активен до {date}. Спасибо за поддержку!",
                      date=datetime.fromtimestamp(lic["expires_at"]).strftime("%d.%m.%Y"))
        elif pro:
            text = tr("Pro активен навсегда. Спасибо за поддержку!")
        else:
            text = tr("Бесплатная версия: в боковой панели показывается небольшой баннер.")
        self.pro_status.setText(text)
        self.btn_pro.setText(tr("Подробнее") if pro else tr("Убрать рекламу…"))
        self.btn_pro.setObjectName("" if pro else "accent")
        self.btn_pro.style().unpolish(self.btn_pro)
        self.btn_pro.style().polish(self.btn_pro)
        self.btn_unlink.setVisible(bool(lic))

    def _unlink_pro(self):
        from .. import monetization as mz
        from .ads import run_bg, tr_license
        if dialogs.question(self, tr("Отвязать ключ?"),
                            tr("Ключ освободится, и его можно будет активировать на другом компьютере. "
                               "Здесь снова появится реклама.")) != dialogs.QMessageBox.Yes:
            return

        def done(_res, err):
            if err:
                dialogs.warning(self, tr("Ошибка"), tr_license(err))
            self.window().pro_changed()

        run_bg(mz.deactivate, done)

    def _about_card(self) -> Card:
        c = Card("info", tr("О программе"))
        c.rows.setContentsMargins(0, 12, 0, 0)
        c.add(_label(APP_NAME, "bigTitle"))
        try:
            from .. import _core
            core = tr("Rust-ядро") + " · " + plural(_core.threads(), "поток|потока|потоков")
        except ImportError:
            core = tr("Rust-ядро не найдено")
        c.add(_label(tr("Версия {v}", v=__version__) + f"  ·  {core}", "muted"))
        c.rows.addSpacing(8)
        c.add(_label(tr("Контроль версий для ваших файлов прямо в «Избранном» Telegram: проекты, история, "
                        "ветки и синхронизация. Данные шифруются на компьютере."), "muted"))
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
            if url == "action:report":
                from .report_dialog import open_report
                b.clicked.connect(lambda _=False: open_report(self.window()))
            else:
                b.setToolTip(url)
                b.clicked.connect(lambda _=False, u=url: QDesktopServices.openUrl(QUrl(u)))
            r = QHBoxLayout()
            r.setContentsMargins(0, 0, 0, 0)
            r.addWidget(b, 1)
            if not url.startswith("action:"):
                ext = QLabel()
                ext.setPixmap(icon("external", theme.MUTED, 16).pixmap(16, 16))
                r.addWidget(ext)
            c.rows.addLayout(r)
        return c

    # ---- статистика и конфиденциальность -----------------------------------------------------

    def _privacy_card(self) -> Card:
        from .. import telemetry
        from . import privacy
        c = Card("chart", tr("Статистика использования"), tr("Помогает понять, что улучшать в T-Hub"))
        self.telemetry_sw = Switch(telemetry.enabled())
        self.telemetry_sw.toggled.connect(telemetry.set_enabled)
        c.row(tr("Отправлять статистику использования"), self.telemetry_sw,
              tr("Страна, версия, запуски и время в приложении, какие функции используются, округлённые "
                 "объёмы и типы ошибок. Никогда — имена файлов и проектов, содержимое, номер телефона "
                 "или аккаунт Telegram. IP-адрес сервер хранит 90 дней только для защиты от злоупотреблений."),
              sep=False)
        iid = _label(tr("ID установки: {id}", id=telemetry.install_id()), "muted")
        iid.setStyleSheet("font-size: 9pt;")
        iid.setTextInteractionFlags(Qt.TextSelectableByMouse)
        iid.setToolTip(tr("Укажите его в запросе о ваших данных"))
        c.add(iid)
        row = QHBoxLayout()
        row.setContentsMargins(0, 8, 0, 0)
        pol = QPushButton(tr("Политика конфиденциальности"))
        pol.setObjectName("flat")
        pol.setCursor(Qt.PointingHandCursor)
        pol.setToolTip(privacy.PRIVACY_URL)
        pol.clicked.connect(lambda _=False: privacy.open_policy(self.window()))
        row.addWidget(pol)
        row.addStretch(1)
        self.btn_forget = QPushButton(tr("Удалить мои данные с сервера"))
        self.btn_forget.setObjectName("dangerLink")
        self.btn_forget.setCursor(Qt.PointingHandCursor)
        self.btn_forget.clicked.connect(lambda _=False: privacy.forget_my_data(self.window()))
        row.addWidget(self.btn_forget)
        c.rows.addLayout(row)
        self.admin_status = _label("", "muted")
        self.admin_status.setStyleSheet("font-size: 9pt;")
        c.add(self.admin_status)
        self.update_admin()
        return c

    def update_admin(self):
        """Строка о доступе к статистике — только для аккаунта администратора."""
        from .. import admin
        on = admin.is_admin()
        self.admin_status.setText(tr("Вы вошли аккаунтом администратора — открыт раздел «Статистика».") if on else "")
        self.admin_status.setVisible(on)

    # ---- данные -------------------------------------------------------------------------------

    def _data_card(self) -> Card:
        c = Card("database", tr("Данные"), tr("Локальные данные приложения и кеш"))
        c.rows.setContentsMargins(0, 14, 0, 4)
        self.cache_info = _label("", "muted")
        c.add(self.cache_info)
        c.rows.addSpacing(10)
        b = QPushButton("  " + tr("Очистить кеш"))
        b.setIcon(icon("trash", theme.TEXT, 16))
        b.setMinimumHeight(38)
        b.clicked.connect(self._clear_cache)
        c.add(b)
        c.rows.addSpacing(8)
        r = QPushButton("  " + tr("Сбросить данные приложения"))
        r.setObjectName("dangerOutline")
        r.setIcon(icon("sync", theme.RED, 16))
        r.setMinimumHeight(38)
        r.clicked.connect(self._reset)
        c.add(r)
        c.rows.addSpacing(10)
        row = QHBoxLayout()
        where = _label(tr("Настройки, вход и ключ хранятся в папке данных приложения."), "muted")
        where.setToolTip(str(config.home()))
        row.addWidget(where, 1)
        o = QPushButton(tr("Открыть папку"))
        o.setObjectName("flat")
        o.clicked.connect(lambda: os.startfile(str(config.home())))
        row.addWidget(o)
        c.rows.addLayout(row)
        self.update_cache_info()
        return c

    def update_cache_info(self):
        size = dir_size(config.cache_dir())
        self.cache_info.setText(tr("Кеш скачанных данных: {size}. Его можно удалить — "
                                   "при необходимости он скачается из Telegram заново.", size=human_size(size)))

    def _clear_cache(self):
        if not self.worker.idle:
            dialogs.information(self, tr("Очистка кеша"), tr("Дождитесь окончания текущей операции."))
            return
        size = dir_size(config.cache_dir())
        if dialogs.question(self, tr("Очистить кеш"), tr("Удалить кеш ({size})? Проекты, версии и "
                            "данные в Telegram не затрагиваются.", size=human_size(size))) != dialogs.QMessageBox.Yes:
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

        self.worker.submit(fn, ok, lambda e: dialogs.warning(self, tr("Ошибка"), str(e)), tr("Очистка кеша…"))

    def _reset(self):
        r = dialogs.question(
            self, tr("Сбросить данные приложения"),
            tr("Будут удалены настройки, список проектов, кеш и вход в Telegram на этом компьютере. "
               "Приложение перезапустится и попросит войти заново.") + "\n\n"
            + tr("Папки проектов на компьютере и все данные в «Избранном» Telegram останутся."))
        if r == dialogs.QMessageBox.Yes:
            self.reset_requested.emit()
