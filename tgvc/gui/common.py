"""Общие элементы интерфейса: просмотр изменений, понятные тексты ошибок, форматирование."""

import difflib
from datetime import datetime

from PySide6.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat
from PySide6.QtWidgets import QLineEdit, QPlainTextEdit

from ..i18n import tr, tr_msg
from ..merge import is_text

APP_NAME = "T-Hub"
MAX_DIFF_BYTES = 3 * 1024 * 1024


def add_reveal(edit: QLineEdit) -> QLineEdit:
    """Скрывает ввод и добавляет «глазик», который показывает / скрывает введённое."""
    from . import theme
    from .painting import icon
    edit.setEchoMode(QLineEdit.Password)
    eye = edit.addAction(icon("eye", theme.MUTED, 16), QLineEdit.TrailingPosition)
    eye.setToolTip(tr("Показать"))

    def toggle():
        hidden = edit.echoMode() == QLineEdit.Password
        edit.setEchoMode(QLineEdit.Normal if hidden else QLineEdit.Password)
        eye.setIcon(icon("eye_off" if hidden else "eye", theme.LINK if hidden else theme.MUTED, 16))
        eye.setToolTip(tr("Скрыть") if hidden else tr("Показать"))

    eye.triggered.connect(toggle)
    return edit


def friendly_error(e: Exception) -> str:
    name = type(e).__name__
    known = {
        "PhoneNumberInvalidError": tr("Неверный номер телефона. Укажите его в формате +380XXXXXXXXX."),
        "PhoneCodeInvalidError": tr("Неверный код подтверждения."),
        "PhoneCodeExpiredError": tr("Срок действия кода истёк. Запросите новый."),
        "PasswordHashInvalidError": tr("Неверный облачный пароль Telegram."),
        "ApiIdInvalidError": tr("Неверные api_id / api_hash. Проверьте их на my.telegram.org."),
        "PhoneNumberBannedError": tr("Этот номер заблокирован в Telegram."),
        "AuthKeyUnregisteredError": tr("Сессия Telegram завершена. Войдите заново."),
        "RemoteConflict": tr_msg(str(e)),
        "NotLoggedIn": tr_msg(str(e)),
        "SessionLost": tr("Сессия Telegram завершена. Войдите заново."),
        "FreshResetAuthorisationForbiddenError": tr("Telegram разрешает менять это не раньше чем через сутки "
                                                    "после входа. Попробуйте завтра."),
    }
    if name in known:
        return known[name]
    if name == "FloodWaitError":
        return tr("Telegram просит подождать {n} с перед повтором.", n=getattr(e, 'seconds', '?'))
    local_fs = (FileNotFoundError, FileExistsError, PermissionError, IsADirectoryError, NotADirectoryError)
    if isinstance(e, local_fs):  # ошибка диска, а не сети — не называем её «нет соединения»
        return tr("Ошибка файла на компьютере: {error}", error=e)
    if isinstance(e, (ConnectionError, OSError)) and not getattr(e, "__module__", "").startswith("tgvc"):
        return tr("Нет соединения с Telegram: {error}", error=e)
    return tr_msg(str(e)) or name


def human_size(n: int) -> str:
    for unit in ("Б", "КБ", "МБ", "ГБ"):
        if n < 1024 or unit == "ГБ":
            return f"{n:.0f} {tr(unit)}" if unit == "Б" else f"{n:.1f} {tr(unit)}"
        n /= 1024
    return str(n)


def human_time(ts: int) -> str:
    d = datetime.fromtimestamp(ts)
    now = datetime.now()
    if d.date() == now.date():
        return tr("сегодня {time}", time=d.strftime("%H:%M"))
    if (now.date() - d.date()).days == 1:
        return tr("вчера {time}", time=d.strftime("%H:%M"))
    return d.strftime("%d.%m.%Y %H:%M")


def make_diff(before: bytes | None, after: bytes | None, path: str) -> str:
    before, after = before or b"", after or b""
    if len(before) > MAX_DIFF_BYTES or len(after) > MAX_DIFF_BYTES:
        return tr("Файл слишком большой для просмотра ({size}).", size=human_size(max(len(before), len(after))))
    if not (is_text(before) and is_text(after)):
        return tr("Бинарный файл: {old} → {new}", old=human_size(len(before)), new=human_size(len(after)))
    lines = list(difflib.unified_diff(
        before.decode().splitlines(), after.decode().splitlines(),
        path, path, lineterm="", n=3))
    if not lines:
        return tr("Содержимое не изменилось.")
    return "\n".join(lines[2:]) if len(lines) > 2 else "\n".join(lines)


class _DiffHighlighter(QSyntaxHighlighter):
    def __init__(self, doc):
        super().__init__(doc)
        self.add = QTextCharFormat()
        self.add.setBackground(QColor(46, 160, 67, 55))
        self.rem = QTextCharFormat()
        self.rem.setBackground(QColor(248, 81, 73, 55))
        self.hunk = QTextCharFormat()
        self.hunk.setForeground(QColor(86, 156, 214))
        self.conf = QTextCharFormat()
        self.conf.setBackground(QColor(255, 170, 0, 70))

    def highlightBlock(self, text):
        if text.startswith("+"):
            self.setFormat(0, len(text), self.add)
        elif text.startswith("-"):
            self.setFormat(0, len(text), self.rem)
        elif text.startswith("@@"):
            self.setFormat(0, len(text), self.hunk)
        elif text.startswith(("<<<<<<<", "=======", ">>>>>>>")):
            self.setFormat(0, len(text), self.conf)


class DiffView(QPlainTextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setLineWrapMode(QPlainTextEdit.NoWrap)
        f = QFont("Cascadia Mono")
        f.setStyleHint(QFont.Monospace)
        f.setPointSize(10)
        self.setFont(f)
        self._hl = _DiffHighlighter(self.document())
        self.setPlaceholderText(tr("Выберите файл, чтобы увидеть изменения"))
        from . import theme
        self.setStyleSheet(f"QPlainTextEdit {{ background: {theme.DIFF_BG}; border: 1px solid {theme.BORDER}; border-radius: 6px; }}")
