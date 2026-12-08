"""Политика конфиденциальности: ссылка, уведомление при первом запуске, удаление данных с сервера."""

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices

from .. import config
from ..i18n import tr
from . import dialogs

PRIVACY_URL = "https://github.com/mcmcmax437/T-Hub/blob/main/PRIVACY.md"
NOTICE_VERSION = 1   # увеличить при существенном изменении политики — уведомление покажется снова


def open_policy() -> None:
    QDesktopServices.openUrl(QUrl(PRIVACY_URL))


def notice_text() -> str:
    return tr("T-Hub отправляет статистику использования: версию, запуски, какие функции используются, "
              "округлённые объёмы и типы ошибок. Ваши файлы и данные Telegram никуда не отправляются. "
              "Для защиты от злоупотреблений сервер хранит IP-адрес 90 дней. Статистику можно выключить, "
              "а данные — удалить в Настройках.")


def maybe_show_notice(parent) -> bool:
    """Показать уведомление, если пользователь ещё не видел текущую редакцию. True — показано."""
    if config.load_config().get("privacy_notice", 0) >= NOTICE_VERSION:
        return False
    d = dialogs.StyledDialog(parent, tr("Конфиденциальность"), "info", notice_text())
    d.add_button(tr("Политика конфиденциальности"), "policy")
    d.add_button(tr("Понятно"), "ok", "accent").setFocus()
    d.exec()
    config.update_config({"privacy_notice": NOTICE_VERSION})
    if d.result_value == "policy":
        open_policy()
    return True


def forget_my_data(parent) -> None:
    """Удалить с сервера все данные этой установки (события, IP-адреса, отчёты)."""
    if dialogs.question(parent, tr("Удалить мои данные с сервера?"),
                        tr("С сервера статистики будут удалены все события, IP-адреса и отчёты этого "
                           "компьютера. Ваши проекты и файлы в Telegram это не затронет.")) != dialogs.QMessageBox.Yes:
        return
    from .. import telemetry
    from .ads import run_bg

    def done(res, err):
        if err:
            dialogs.warning(parent, tr("Не удалось удалить данные"), str(err))
            return
        dialogs.information(parent, tr("Данные удалены"),
                            tr("Данные этого компьютера удалены с сервера. Если статистика включена, "
                               "новые события будут собираться заново — её можно выключить выше."))

    run_bg(telemetry.forget, done)
