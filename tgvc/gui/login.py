"""Окно входа: QR-код (основной способ) или номер телефона → облачный пароль → пароль шифрования."""

import os

from PySide6.QtCore import QObject, QRect, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QStackedWidget,
                               QVBoxLayout, QWidget)

from .. import config
from .. import i18n
from ..app_credentials import get_api
from ..i18n import tr
from ..keys import (MIN_PASSWORD, create_key, encryption_chosen, encryption_on, find_key_record, set_encryption,
                    unlock_key)
from ..remote import is_local_backend, open_remote
from . import encryption, theme
from .common import APP_NAME, add_reveal, friendly_error
from .painting import icon

QR_SIZE = 232


def qr_pixmap(text: str, size: int = QR_SIZE) -> QPixmap:
    """QR-код всегда тёмный на белом (камера Telegram читает его в любой теме)."""
    import segno
    qr = segno.make(text, error="m")
    rows = list(qr.matrix_iter(scale=1, border=2))
    n = len(rows)
    img = QImage(n, n, QImage.Format_RGB32)
    img.fill(QColor("white"))
    dark = QColor(20, 24, 31).rgb()
    for y, row in enumerate(rows):
        for x, v in enumerate(row):
            if v:
                img.setPixel(x, y, dark)
    scale = max(1, size // n)
    pm = QPixmap.fromImage(img.scaled(n * scale, n * scale, Qt.IgnoreAspectRatio, Qt.FastTransformation))
    # скруглённая белая подложка
    out = QPixmap(pm.width() + 16, pm.height() + 16)
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor("white"))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(QRect(0, 0, out.width(), out.height()), 14, 14)
    p.drawPixmap(8, 8, pm)
    p.end()
    return out


def _link(text: str, subtle: bool = False) -> QPushButton:
    b = QPushButton(text)
    b.setObjectName("subtleLink" if subtle else "link")
    b.setCursor(Qt.PointingHandCursor)
    return b


def _title(text: str) -> QLabel:
    t = QLabel(text)
    t.setObjectName("bigTitle")
    t.setWordWrap(True)
    return t


def _desc(text: str) -> QLabel:
    d = QLabel(text)
    d.setObjectName("muted")
    d.setWordWrap(True)
    d.setOpenExternalLinks(True)
    d.setTextFormat(Qt.RichText)
    d.setStyleSheet("font-size: 10pt;")
    return d


def _icon_tile(name: str) -> QLabel:
    """Иконка шага в скруглённом квадрате над заголовком."""
    size = 44
    pm = QPixmap(size * 2, size * 2)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QColor(theme.BORDER_STRONG))
    p.setBrush(QColor(theme.CARD))
    p.drawRoundedRect(QRect(0, 0, size - 1, size - 1), 10, 10)
    p.drawPixmap(11, 11, icon(name, theme.TEXT, 22).pixmap(22, 22))
    p.end()
    lbl = QLabel()
    lbl.setPixmap(pm)
    lbl.setFixedSize(size, size)
    return lbl


class _Page(QWidget):
    def __init__(self, title: str, text: str, button: str = "", tile: str = "lock"):
        super().__init__()
        lay = self._lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(_icon_tile(tile))
        lay.addSpacing(16)
        lay.addWidget(_title(title))
        lay.addSpacing(6)
        lay.addWidget(_desc(text))
        lay.addSpacing(20)
        self.fields = QVBoxLayout()
        self.fields.setSpacing(4)
        lay.addLayout(self.fields)
        lay.addSpacing(6)
        self.error = QLabel()
        self.error.setObjectName("error")
        self.error.setWordWrap(True)
        lay.addWidget(self.error)
        lay.addStretch(1)
        self.button = QPushButton(button or tr("Далее"))
        self.button.setObjectName("accent")
        self.button.setDefault(True)
        self.button.setMinimumHeight(40)
        self.button.setCursor(Qt.PointingHandCursor)
        lay.addWidget(self.button)
        lay.addSpacing(10)
        self.bottom = QHBoxLayout()
        self.bottom.addStretch(1)
        lay.addLayout(self.bottom)

    def field(self, label: str, password: bool = False, placeholder: str = "") -> QLineEdit:
        lbl = QLabel(label)
        lbl.setObjectName("fieldLabel")
        e = QLineEdit()
        e.setObjectName("big")
        if password:  # пароли, коды, api_hash — скрыты, «глазик» показывает введённое
            add_reveal(e)
        e.setPlaceholderText(placeholder)
        e.returnPressed.connect(self.button.click)
        if self.fields.count():
            self.fields.addSpacing(10)
        self.fields.addWidget(lbl)
        self.fields.addWidget(e)
        return e

    def add_left(self, w: QWidget):
        self.bottom.insertWidget(0, w)

    def add_option(self, text: str) -> QPushButton:
        """Вторая крупная кнопка под главной (выбор из двух вариантов)."""
        b = QPushButton(text)
        b.setMinimumHeight(40)
        b.setCursor(Qt.PointingHandCursor)
        i = self._lay.indexOf(self.button)
        self._lay.insertSpacing(i + 1, 8)
        self._lay.insertWidget(i + 2, b)
        return b


class _QrPage(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(_icon_tile("qr"))
        lay.addSpacing(16)
        lay.addWidget(_title(tr("Вход через Telegram")))
        lay.addSpacing(6)
        lay.addWidget(_desc(tr("Отсканируйте QR-код в приложении Telegram на телефоне.")))
        lay.addSpacing(18)
        row = QHBoxLayout()
        row.setSpacing(24)
        self.qr = QLabel(tr("Загрузка QR-кода…"))
        self.qr.setObjectName("muted")
        self.qr.setFixedSize(QR_SIZE + 16, QR_SIZE + 16)
        self.qr.setAlignment(Qt.AlignCenter)
        self.qr.setStyleSheet(f"background: {theme.CARD}; border: 1px solid {theme.BORDER}; border-radius: 14px;")
        row.addWidget(self.qr)
        steps = QVBoxLayout()
        steps.setSpacing(12)
        for i, text in enumerate((tr("Откройте Telegram на телефоне"),
                                  "<b>" + tr("Настройки → Устройства") + "</b>",
                                  "<b>" + tr("Подключить устройство") + "</b>",
                                  tr("Наведите камеру на этот код")), 1):
            r = QHBoxLayout()
            r.setSpacing(10)
            n = QLabel(str(i))
            n.setFixedSize(24, 24)
            n.setAlignment(Qt.AlignCenter)
            n.setStyleSheet(f"background: {theme.SELECTED}; border-radius: 12px; font-weight: 600;")
            r.addWidget(n, 0, Qt.AlignTop)
            t = QLabel(text)
            t.setWordWrap(True)
            t.setTextFormat(Qt.RichText)
            r.addWidget(t, 1)
            steps.addLayout(r)
        steps.addStretch(1)
        row.addLayout(steps, 1)
        lay.addLayout(row)
        lay.addSpacing(10)
        self.error = QLabel()
        self.error.setObjectName("error")
        self.error.setWordWrap(True)
        lay.addWidget(self.error)
        lay.addStretch(1)
        bottom = QHBoxLayout()
        self.phone_link = QPushButton("  " + tr("Войти по номеру телефона"))
        self.phone_link.setIcon(icon("phone", theme.TEXT, 16))
        self.phone_link.setCursor(Qt.PointingHandCursor)
        self.phone_link.setMinimumHeight(38)
        bottom.addWidget(self.phone_link, 1)
        self.retry = QPushButton(tr("Обновить код"))
        self.retry.setObjectName("accent")
        self.retry.setMinimumHeight(38)
        self.retry.hide()
        bottom.addWidget(self.retry)
        lay.addLayout(bottom)
        lay.addSpacing(8)
        self.api_link = _link(tr("Использовать свой api_id…"), subtle=True)
        lay.addWidget(self.api_link, 0, Qt.AlignHCenter)


def _brand_panel(on_language=None) -> QWidget:
    w = QWidget()
    w.setObjectName("brandPanel")
    w.setFixedWidth(300)
    lay = QVBoxLayout(w)
    lay.setContentsMargins(30, 36, 30, 26)
    lay.setSpacing(0)
    logo = QLabel()
    path = os.path.join(os.path.dirname(__file__), "icon.png")
    if os.path.exists(path):
        pm = QPixmap(path).scaled(112, 112, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        pm.setDevicePixelRatio(2)
        logo.setPixmap(pm)
    lay.addWidget(logo)
    lay.addSpacing(16)
    name = QLabel(APP_NAME)
    name.setObjectName("brandName")
    lay.addWidget(name)
    sub = QLabel(tr("Контроль версий в вашем «Избранном» Telegram"))
    sub.setObjectName("muted")
    sub.setWordWrap(True)
    lay.addWidget(sub)
    lay.addSpacing(34)
    for ic, title, text in (("cloud", tr("Хранится в «Избранном»"), tr("Никаких каналов и сторонних серверов")),
                            ("shield", tr("Шифрование — на ваш выбор"), tr("AES-256 на компьютере, до отправки")),
                            ("branch", tr("Версии и ветки"), tr("История, откат и синхронизация"))):
        r = QHBoxLayout()
        r.setSpacing(12)
        i = QLabel()
        i.setPixmap(icon(ic, theme.LINK, 20).pixmap(20, 20))
        r.addWidget(i, 0, Qt.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(1)
        col.addWidget(QLabel(f"<b>{title}</b>"))
        d = QLabel(text)
        d.setObjectName("muted")
        d.setWordWrap(True)
        col.addWidget(d)
        r.addLayout(col, 1)
        lay.addLayout(r)
        lay.addSpacing(18)
    lay.addStretch(1)
    if on_language:  # выбор языка до входа; смена — перезапуск окна
        lang = QComboBox()
        lang.addItem(icon("globe", theme.TEXT, 16), tr("Язык системы"), "system")
        for code, name in i18n.LANGS.items():
            lang.addItem(icon("globe", theme.TEXT, 16), name, code)
        saved = config.load_config().get("language", "system")
        lang.setCurrentIndex(max(0, lang.findData(saved)))
        lang.currentIndexChanged.connect(lambda _: on_language(lang.currentData()))
        lay.addWidget(lang)
        lay.addSpacing(14)
    foot = QLabel(tr("Вход выполняется напрямую в Telegram. Пароли не покидают этот компьютер."))
    foot.setObjectName("muted")
    foot.setWordWrap(True)
    foot.setStyleSheet("font-size: 8.5pt;")
    lay.addWidget(foot)
    return w


class _QrSignals(QObject):
    url = Signal(str)


class LoginDialog(QDialog):
    def __init__(self, worker, parent=None, key_only: bool = False):
        """key_only — только ввести / создать пароль шифрования (включение шифрования в настройках)."""
        super().__init__(parent)
        self.worker = worker
        self.key_only = key_only
        self.account = None
        self.key_record = None
        self.wants_restart = False  # пользователь сменил язык — app перезапустит приложение
        self._qr_stop = True
        self._qr_running = False
        self._qr_signals = _QrSignals()
        self._qr_signals.url.connect(self._show_qr)
        self.setWindowTitle(tr("{app} — вход", app=APP_NAME))
        self.setFixedSize(900, 560)
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(_brand_panel(self._change_language))
        right = QVBoxLayout()
        right.setContentsMargins(44, 40, 44, 18)
        self.stack = QStackedWidget()
        right.addWidget(self.stack, 1)
        self.status = QLabel("")
        self.status.setObjectName("muted")
        self.status.setStyleSheet("font-size: 8.5pt;")
        self.status.setAlignment(Qt.AlignCenter)
        self.status.setFixedHeight(18)
        right.addWidget(self.status)
        root.addLayout(right, 1)
        worker.bridge.busy.connect(self._on_busy)

        # Ожидание подключения
        self.p_wait = _Page(tr("Подключение к Telegram…"), tr("Секунду, устанавливаем соединение."), tr("Повторить"), "sync")
        self.p_wait.button.clicked.connect(self._connect)

        # QR-код
        self.p_qr = _QrPage()
        self.p_qr.phone_link.clicked.connect(self._go_phone)
        self.p_qr.retry.clicked.connect(self._start_qr)
        self.p_qr.api_link.clicked.connect(self._go_api)

        # Свой api_id (для продвинутых или если ключи не встроены в сборку)
        self.p_api = _Page(tr("Свой api_id"), tr("Получите <b>api_id</b> и <b>api_hash</b> на "
                           "<a href='https://my.telegram.org'>my.telegram.org</a> → "
                           "API development tools. Они хранятся только на этом компьютере."), tr("Подключиться"), "gear")
        self.api_id = self.p_api.field("api_id", placeholder=tr("число"))
        self.api_hash = self.p_api.field("api_hash", password=True, placeholder=tr("32 символа"))
        self.p_api.button.clicked.connect(self._submit_api)
        self.api_back = _link("← " + tr("Назад"))
        self.api_back.clicked.connect(self._go_qr)
        self.p_api.add_left(self.api_back)

        # Телефон
        self.p_phone = _Page(tr("Вход по номеру телефона"), tr("Код подтверждения придёт в приложение Telegram."),
                             tr("Получить код"), "phone")
        self.phone = self.p_phone.field(tr("Телефон"), placeholder="+380XXXXXXXXX")
        self.p_phone.button.clicked.connect(self._submit_phone)
        back = _link("← " + tr("Вход по QR-коду"))
        back.clicked.connect(self._go_qr)
        self.p_phone.add_left(back)

        # Код
        self.p_code = _Page(tr("Код подтверждения"), tr("Введите код из сообщения от Telegram."), tr("Войти"), "check")
        self.code = self.p_code.field(tr("Код"), password=True)
        self.p_code.button.clicked.connect(self._submit_code)
        back = _link("← " + tr("Изменить номер"))
        back.clicked.connect(lambda: self._show(self.p_phone))
        self.p_code.add_left(back)

        # Облачный пароль
        self.p_2fa = _Page(tr("Облачный пароль"), tr("На аккаунте включена двухэтапная аутентификация. "
                           "Введите облачный пароль Telegram."), tr("Войти"), "lock")
        self.pw_2fa = self.p_2fa.field(tr("Пароль"), password=True)
        self.p_2fa.button.clicked.connect(self._submit_2fa)

        # Пароль шифрования: разблокировать
        self.p_unlock = _Page(tr("Пароль шифрования"),
                              tr("В вашем «Избранном» уже есть ключ {app}. Введите пароль шифрования, "
                                 "который вы задали при первом входе.", app=APP_NAME), tr("Разблокировать"), "key")
        self.pw_unlock = self.p_unlock.field(tr("Пароль"), password=True)
        self.p_unlock.button.clicked.connect(self._submit_unlock)

        # Пароль шифрования: создать
        self.p_create = _Page(tr("Создайте пароль шифрования"),
                              tr("Им шифруются все данные перед отправкой в Telegram — даже Telegram "
                                 "не сможет их прочитать. <b>Без этого пароля восстановить данные "
                                 "невозможно</b>, запишите его в надёжном месте."), tr("Создать ключ"), "shield")
        self.pw_new1 = self.p_create.field(tr("Пароль"), password=True,
                                           placeholder=tr("не короче {n} символов", n=MIN_PASSWORD))
        self.pw_new2 = self.p_create.field(tr("Повторите"), password=True)
        self.p_create.button.clicked.connect(self._submit_create)

        # Шифровать или нет — спрашиваем один раз, потом меняется в настройках
        self.p_mode = _Page(tr("Шифровать данные?"), encryption.explain(), tr("Шифровать (рекомендуется)"), "shield")
        self.p_mode.button.clicked.connect(lambda: self._choose_mode(True))
        self.btn_plain = self.p_mode.add_option(tr("Не шифровать — видеть файлы в «Избранном»"))
        self.btn_plain.clicked.connect(lambda: self._choose_mode(False))

        for p in (self.p_wait, self.p_qr, self.p_api, self.p_phone, self.p_code, self.p_2fa,
                  self.p_mode, self.p_unlock, self.p_create):
            self.stack.addWidget(p)

        if key_only:
            self.setWindowTitle(tr("{app} — пароль шифрования", app=APP_NAME))
            self._prepare_key()
        elif is_local_backend():
            self._prepare_key()
        elif get_api() is None:
            self._show(self.p_api)
            self.api_back.hide()
        else:
            self._connect()

    # ---- общее -------------------------------------------------------------------

    def _show(self, page, error: str = ""):
        self.stack.setCurrentWidget(page)
        if hasattr(page, "error"):
            page.error.setText(error)
        page.setEnabled(True)
        first = page.findChild(QLineEdit)
        if first:
            first.setFocus()

    def _change_language(self, code: str):
        cfg = config.load_config()
        cfg["language"] = code
        config.save_config(cfg)
        if i18n.resolve(code) != i18n.current:
            self.wants_restart = True
            self.reject()

    def _run(self, page, fn, on_ok, label=""):
        label = label or tr("Подключение…")
        if hasattr(page, "error"):
            page.error.setText("")
        page.setEnabled(False)

        def ok(res):
            page.setEnabled(True)
            on_ok(res)

        self.worker.submit(fn, ok, lambda e: self._show(page, friendly_error(e)), label)

    def _on_busy(self, busy: bool, label: str):
        self.status.setText(label if busy and label else "")

    def done(self, result):
        self._qr_stop = True  # остановить ожидание QR при закрытии окна
        super().done(result)

    # ---- подключение и QR --------------------------------------------------------------

    def _connect(self):
        self._show(self.p_wait)
        self.p_wait.button.hide()

        def fn():
            r = open_remote(require_auth=False)
            self.worker.set_remote(r)
            return r.is_authorized()

        def ok(authorized):
            if authorized:
                self._prepare_key()
            else:
                self._go_qr()

        def err(e):
            self.p_wait.button.show()
            self._show(self.p_wait, friendly_error(e))

        self.worker.submit(fn, ok, err, tr("Подключение к Telegram…"))

    def _go_qr(self):
        self._show(self.p_qr)
        self._start_qr()

    def _start_qr(self):
        self.p_qr.retry.hide()
        self.p_qr.error.setText("")
        self._qr_stop = False
        if self._qr_running:
            return
        self._qr_running = True
        self.p_qr.qr.setText(tr("Загрузка QR-кода…"))

        def fn():
            return self.worker.remote().qr_login(self._qr_signals.url.emit, lambda: self._qr_stop)

        def ok(res):
            self._qr_running = False
            if res is True:
                self._prepare_key()
            elif res is False:
                self._show(self.p_2fa)
            elif not self._qr_stop:  # отменили и сразу вернулись к QR
                self._start_qr()

        def err(e):
            self._qr_running = False
            if self.stack.currentWidget() is self.p_qr:
                self.p_qr.error.setText(friendly_error(e))
                self.p_qr.retry.show()

        self.worker.submit(fn, ok, err)

    def _show_qr(self, url: str):
        self.p_qr.qr.setPixmap(qr_pixmap(url))

    def _go_phone(self):
        self._qr_stop = True
        self._show(self.p_phone)

    def _go_api(self):
        self._qr_stop = True
        api = get_api()
        if api and not self.api_id.text():
            cfg = config.load_config()
            if cfg.get("api_id"):
                self.api_id.setText(str(cfg["api_id"]))
                self.api_hash.setText(cfg.get("api_hash", ""))
        self._show(self.p_api)

    def _submit_api(self):
        api_id, api_hash = self.api_id.text().strip(), self.api_hash.text().strip()
        if not api_id.isdigit() or len(api_hash) != 32:
            self.p_api.error.setText(tr("Проверьте api_id (число) и api_hash (32 символа)."))
            return
        cfg = config.load_config()
        cfg.update(api_id=int(api_id), api_hash=api_hash, backend="telegram")
        config.save_config(cfg)
        self.worker.submit(self.worker.reset_remote)
        self._connect()

    # ---- телефон ---------------------------------------------------------------------

    def _submit_phone(self):
        phone = self.phone.text().strip().replace(" ", "").replace("-", "")
        if not phone.startswith("+"):
            phone = "+" + phone
        self._run(self.p_phone, lambda: self.worker.remote().send_code(phone),
                  lambda _: self._show(self.p_code), tr("Отправка кода…"))

    def _submit_code(self):
        code = self.code.text().strip()
        self._run(self.p_code, lambda: self.worker.remote().sign_in_code(code),
                  lambda done: self._prepare_key() if done else self._show(self.p_2fa), tr("Вход…"))

    def _submit_2fa(self):
        pw = self.pw_2fa.text()
        self._run(self.p_2fa, lambda: self.worker.remote().sign_in_password(pw),
                  lambda _: self._prepare_key(), tr("Проверка пароля…"))

    # ---- ключ шифрования -------------------------------------------------------------

    def _prepare_key(self):
        page = self.stack.currentWidget()

        def fn():
            r = self.worker.remote()
            return r.me(), find_key_record(r)

        def ok(res):
            self.account, self.key_record = res
            cfg = config.load_config()
            cfg.setdefault("author", self.account["name"])
            config.save_config(cfg)
            if self.key_only:
                self._show_key_page()
            elif not encryption_chosen():
                self._show(self.p_mode)
            elif encryption_on():
                self._show_key_page()
            else:
                self.accept()  # шифрование выключено — пароль не нужен

        self._run(page, fn, ok, tr("Поиск ключа в «Избранном»…"))

    def _show_key_page(self):
        self._show(self.p_unlock if self.key_record else self.p_create)

    def _choose_mode(self, encrypt: bool):
        set_encryption(encrypt)
        if encrypt:
            self._show_key_page()
        else:
            self.accept()

    def _submit_unlock(self):
        pw = self.pw_unlock.text()
        self._run(self.p_unlock, lambda: unlock_key(self.key_record, self.account["id"], pw),
                  lambda _: self.accept(), tr("Проверка пароля…"))

    def _submit_create(self):
        p1, p2 = self.pw_new1.text(), self.pw_new2.text()
        if p1 != p2:
            self.p_create.error.setText(tr("Пароли не совпадают."))
            return
        if len(p1) < MIN_PASSWORD:
            self.p_create.error.setText(tr("Пароль должен быть не короче {n} символов.", n=MIN_PASSWORD))
            return
        self._run(self.p_create, lambda: create_key(self.worker.remote(), self.account["id"], p1),
                  lambda _: self.accept(), tr("Создание ключа…"))
