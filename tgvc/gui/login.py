"""Мастер входа: API-ключи → телефон → код → облачный пароль → пароль шифрования."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QStackedWidget, QVBoxLayout, QWidget)

from .. import config
from ..keys import MIN_PASSWORD, create_key, find_key_record, unlock_key
from ..remote import is_local_backend, open_remote
from .common import APP_NAME, friendly_error


class _Page(QWidget):
    def __init__(self, title: str, text: str, button: str = "Далее"):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        t = QLabel(title)
        f = t.font()
        f.setPointSize(16)
        f.setBold(True)
        t.setFont(f)
        lay.addWidget(t)
        d = QLabel(text)
        d.setWordWrap(True)
        d.setOpenExternalLinks(True)
        d.setTextFormat(Qt.RichText)
        lay.addWidget(d)
        self.form = QFormLayout()
        self.form.setSpacing(8)
        lay.addLayout(self.form)
        self.error = QLabel()
        self.error.setStyleSheet("color: #e5534b;")
        self.error.setWordWrap(True)
        lay.addWidget(self.error)
        lay.addStretch(1)
        row = QHBoxLayout()
        row.addStretch(1)
        self.button = QPushButton(button)
        self.button.setDefault(True)
        self.button.setMinimumWidth(120)
        row.addWidget(self.button)
        lay.addLayout(row)

    def field(self, label: str, password: bool = False, placeholder: str = "") -> QLineEdit:
        e = QLineEdit()
        e.setMinimumHeight(30)
        if password:
            e.setEchoMode(QLineEdit.Password)
        e.setPlaceholderText(placeholder)
        e.returnPressed.connect(self.button.click)
        self.form.addRow(label, e)
        return e


class LoginDialog(QDialog):
    def __init__(self, worker, parent=None):
        super().__init__(parent)
        self.worker = worker
        self.account = None
        self.key_record = None
        self.setWindowTitle(f"{APP_NAME} — вход")
        self.setMinimumSize(480, 360)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 20)
        self.stack = QStackedWidget()
        lay.addWidget(self.stack)

        # 1. API
        self.p_api = _Page("Подключение к Telegram",
                           "Получите <b>api_id</b> и <b>api_hash</b> на "
                           "<a href='https://my.telegram.org'>my.telegram.org</a> → "
                           "API development tools. Они хранятся только на этом компьютере.")
        self.api_id = self.p_api.field("api_id", placeholder="число")
        self.api_hash = self.p_api.field("api_hash", placeholder="32 символа")
        self.p_api.button.clicked.connect(self._submit_api)

        # 2. Телефон
        self.p_phone = _Page("Номер телефона", "Укажите номер аккаунта Telegram. "
                             "Код подтверждения придёт в приложение Telegram.", "Получить код")
        self.phone = self.p_phone.field("Телефон", placeholder="+380XXXXXXXXX")
        self.p_phone.button.clicked.connect(self._submit_phone)

        # 3. Код
        self.p_code = _Page("Код подтверждения", "Введите код из сообщения от Telegram.", "Войти")
        self.code = self.p_code.field("Код")
        self.p_code.button.clicked.connect(self._submit_code)

        # 4. Облачный пароль
        self.p_2fa = _Page("Облачный пароль", "На аккаунте включена двухэтапная аутентификация. "
                           "Введите облачный пароль Telegram.", "Войти")
        self.pw_2fa = self.p_2fa.field("Пароль", password=True)
        self.p_2fa.button.clicked.connect(self._submit_2fa)

        # 5a. Разблокировать ключ
        self.p_unlock = _Page("Пароль шифрования",
                              f"В «Избранном» уже есть ключ {APP_NAME}. Введите пароль шифрования, "
                              "который вы задали при первом входе.", "Готово")
        self.pw_unlock = self.p_unlock.field("Пароль", password=True)
        self.p_unlock.button.clicked.connect(self._submit_unlock)

        # 5b. Создать ключ
        self.p_create = _Page("Создайте пароль шифрования",
                              "Им шифруются все данные перед отправкой в Telegram. "
                              "<b>Без этого пароля восстановить данные невозможно</b> — "
                              "запишите его в надёжном месте.", "Создать")
        self.pw_new1 = self.p_create.field("Пароль", password=True, placeholder=f"не короче {MIN_PASSWORD} символов")
        self.pw_new2 = self.p_create.field("Повторите", password=True)
        self.p_create.button.clicked.connect(self._submit_create)

        for p in (self.p_api, self.p_phone, self.p_code, self.p_2fa, self.p_unlock, self.p_create):
            self.stack.addWidget(p)

        cfg = config.load_config()
        if is_local_backend():
            self._prepare_key()
        elif cfg.get("api_id") and cfg.get("api_hash"):
            self.api_id.setText(str(cfg["api_id"]))
            self.api_hash.setText(cfg["api_hash"])
            self._connect()
        else:
            self._show(self.p_api)

    # ---- общее -------------------------------------------------------------------

    def _show(self, page: _Page, error: str = ""):
        self.stack.setCurrentWidget(page)
        page.error.setText(error)
        page.button.setEnabled(True)
        page.setEnabled(True)
        first = page.findChild(QLineEdit)
        if first:
            first.setFocus()

    def _run(self, page: _Page, fn, on_ok, label="Подключение…"):
        page.error.setText("")
        page.setEnabled(False)
        page.button.setText(page.button.text())

        def ok(res):
            page.setEnabled(True)
            on_ok(res)

        def err(e):
            self._show(page, friendly_error(e))

        self.worker.submit(fn, ok, err, label)

    # ---- шаги -----------------------------------------------------------------------

    def _submit_api(self):
        api_id, api_hash = self.api_id.text().strip(), self.api_hash.text().strip()
        if not api_id.isdigit() or len(api_hash) < 16:
            self.p_api.error.setText("Проверьте api_id (число) и api_hash.")
            return
        cfg = config.load_config()
        cfg.update(api_id=int(api_id), api_hash=api_hash, backend="telegram")
        config.save_config(cfg)
        self._connect()

    def _connect(self):
        self._show(self.p_api)

        def fn():
            r = open_remote(require_auth=False)
            self.worker.set_remote(r)
            return r.is_authorized()

        self._run(self.p_api, fn, lambda authorized: self._prepare_key() if authorized else self._show(self.p_phone))

    def _submit_phone(self):
        phone = self.phone.text().strip().replace(" ", "")
        self._run(self.p_phone, lambda: self.worker.remote().send_code(phone),
                  lambda _: self._show(self.p_code))

    def _submit_code(self):
        code = self.code.text().strip()
        self._run(self.p_code, lambda: self.worker.remote().sign_in_code(code),
                  lambda done: self._prepare_key() if done else self._show(self.p_2fa))

    def _submit_2fa(self):
        pw = self.pw_2fa.text()
        self._run(self.p_2fa, lambda: self.worker.remote().sign_in_password(pw),
                  lambda _: self._prepare_key())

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
            self._show(self.p_unlock if self.key_record else self.p_create)

        self._run(page, fn, ok, "Поиск ключа в «Избранном»…")

    def _submit_unlock(self):
        pw = self.pw_unlock.text()
        self._run(self.p_unlock, lambda: unlock_key(self.key_record, self.account["id"], pw),
                  lambda _: self.accept(), "Проверка пароля…")

    def _submit_create(self):
        p1, p2 = self.pw_new1.text(), self.pw_new2.text()
        if p1 != p2:
            self.p_create.error.setText("Пароли не совпадают.")
            return
        if len(p1) < MIN_PASSWORD:
            self.p_create.error.setText(f"Пароль должен быть не короче {MIN_PASSWORD} символов.")
            return
        self._run(self.p_create, lambda: create_key(self.worker.remote(), self.account["id"], p1),
                  lambda _: self.accept(), "Создание ключа…")
