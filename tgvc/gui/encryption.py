"""Выбор режима хранения: с шифрованием или открыто (файлы видны в «Избранном»)."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog

from ..i18n import tr
from ..keys import encryption_chosen, set_encryption, stored_cipher
from . import dialogs
from .common import APP_NAME


def explain() -> str:
    return tr("<b>С шифрованием</b> файлы уходят в «Избранное» зашифрованными пакетами — "
              "прочитать их можно только в {app} с вашим паролем.<br><br>"
              "<b>Без шифрования</b> каждый файл виден в «Избранном» как обычный документ: "
              "его можно открыть и скачать прямо в Telegram.<br><br>"
              "Выбор можно изменить в настройках. Уже отправленные проекты сохраняют "
              "свой режим.", app=APP_NAME)


def ask_once(parent, worker) -> None:
    """Спросить один раз (для тех, кто входил до появления выбора). Закрыли окно — спросим в следующий раз."""
    if encryption_chosen():
        return
    d = dialogs.StyledDialog(parent, tr("Шифровать данные?"), "shield")
    d.add_text(explain()).setTextFormat(Qt.RichText)
    d.setMaximumWidth(680)
    d.add_button(tr("Не шифровать"), False, "plain")
    d.add_button(tr("Шифровать (рекомендуется)"), True, "accent").setFocus()
    d.exec()
    if d.result_value is True:
        enable(parent, worker)
    elif d.result_value is False:
        set_encryption(False)


def enable(parent, worker) -> bool:
    """Включить шифрование новых проектов. Если пароль на этом компьютере не вводили — спросить его."""
    if stored_cipher() is None:
        from .login import LoginDialog
        if LoginDialog(worker, parent, key_only=True).exec() != QDialog.Accepted:
            return False
    set_encryption(True)
    return True


def disable(parent) -> bool:
    d = dialogs.StyledDialog(parent, tr("Отключить шифрование?"), "warn")
    d.add_text(tr("Новые проекты будут храниться в «Избранном» открыто: каждый файл — обычным документом, "
                  "который видит любой, у кого есть доступ к вашему Telegram.<br><br>"
                  "Уже отправленные проекты останутся зашифрованными.")).setTextFormat(Qt.RichText)
    d.add_button(tr("Отмена"), None)
    d.add_button(tr("Отключить"), True, "danger").setFocus()
    d.exec()
    if d.result_value is True:
        set_encryption(False)
        return True
    return False
