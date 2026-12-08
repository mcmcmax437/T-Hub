"""Политика конфиденциальности: просмотр в приложении, принятие/отказ при первом запуске, удаление данных с сервера.

Текст — PRIVACY.md из корня репозитория (в exe кладётся рядом с этим модулем). Пока пользователь не сделал
выбор, статистика копится только локально и не отправляется (telemetry.consented()).
«Отклонить» выключает статистику; приложение работает как обычно.
"""

import os
import re

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QLabel, QPushButton, QTextBrowser

from .. import config, i18n, telemetry
from ..i18n import tr
from . import dialogs

PRIVACY_URL = "https://github.com/mcmcmax437/T-Hub/blob/main/PRIVACY.md"
NOTICE_VERSION = telemetry.POLICY_VERSION   # увеличить там при существенном изменении политики


def _policy_path() -> str | None:
    here = os.path.dirname(os.path.abspath(__file__))
    for p in (os.path.join(here, "PRIVACY.md"),                        # в собранном exe
              os.path.join(here, os.pardir, os.pardir, "PRIVACY.md")):  # из исходников
        if os.path.isfile(p):
            return p
    return None


def policy_markdown(lang: str | None = None) -> str:
    """Раздел политики на языке интерфейса: украинский для uk/ru, английский для остальных."""
    p = _policy_path()
    if not p:
        return ""
    with open(p, encoding="utf-8") as f:
        md = f.read()
    lang = lang or i18n.current
    m = re.search(r"^## (Українська|English)\s*$", md, re.M)
    head = md[:m.start()] if m else ""
    parts = dict(re.findall(r"^## (Українська|English)\s*\n(.*?)(?=^## |\Z)", md, re.M | re.S))
    body = parts.get("Українська" if lang in ("uk", "ru") else "English")
    if not body:
        return md
    title = re.search(r"^# .*$", head, re.M)
    meta = re.search(r"^\*\*Редакція.*$", head, re.M)
    out = (title.group(0) + "\n\n" if title else "") + (meta.group(0) + "\n\n" if meta else "") + body
    return re.sub(r"\n---\s*\n*$", "\n", out.strip()) + "\n"


class PolicyDialog(dialogs.StyledDialog):
    """Окно с полным текстом политики.

    consent=True — первый запуск: «Принять» доступна сразу, «Отклонить» — только после прокрутки до конца.
    consent=False — просто чтение (из Настроек), кнопка «Закрыть».
    """

    def __init__(self, parent, consent: bool):
        super().__init__(parent, tr("Политика конфиденциальности"), "shield",
                         notice_text() if consent else "")
        self.setMinimumWidth(720)
        self.setMaximumWidth(16777215)
        self.resize(780, 640)
        self.view = QTextBrowser()
        self.view.setOpenExternalLinks(True)
        self.view.setMinimumHeight(360)
        self.view.document().setDocumentMargin(10)
        md = policy_markdown()
        if md:
            self.view.setMarkdown(md)
        else:
            self.view.setHtml(f'<p><a href="{PRIVACY_URL}">{PRIVACY_URL}</a></p>')
        self.body.addWidget(self.view, 1)
        self.read_to_end = False
        web = QPushButton(tr("Открыть в браузере"))
        web.setObjectName("flat")
        web.setAutoDefault(False)
        web.setCursor(Qt.PointingHandCursor)
        web.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(PRIVACY_URL)))
        self.buttons.insertWidget(0, web)  # слева, отдельно от выбора
        if consent:
            self.hint = QLabel(tr("Чтобы отклонить, дочитайте политику до конца"))
            self.hint.setObjectName("muted")
            self.hint.setStyleSheet("font-size: 9pt;")
            self.buttons.insertWidget(2, self.hint)
            self.btn_decline = self.add_button(tr("Отклонить"), "decline")  # обычная кнопка, не «опасная»
            self.btn_decline.setEnabled(False)
            self.btn_decline.setToolTip(tr("Чтобы отклонить, дочитайте политику до конца"))
            self.btn_accept = self.add_button(tr("Принять"), "accept", "accent")
            self.btn_accept.setFocus()
            sb = self.view.verticalScrollBar()
            sb.valueChanged.connect(self._check_end)
            sb.rangeChanged.connect(lambda *_: self._check_end())
            QTimer.singleShot(0, self._check_end)
        else:
            self.add_button(tr("Закрыть"), "close", "accent").setFocus()

    def _check_end(self, *_):
        sb = self.view.verticalScrollBar()
        if self.read_to_end:
            return
        if sb.maximum() == 0 and not self.isVisible():
            return  # ещё не разложено — размер прокрутки неизвестен
        if sb.value() >= sb.maximum() - 4:
            self.read_to_end = True
            self.btn_decline.setEnabled(True)
            self.btn_decline.setToolTip("")
            self.hint.hide()

    def keyPressEvent(self, e):  # Esc не считается выбором — окно просто остаётся
        if e.key() == Qt.Key_Escape and hasattr(self, "btn_accept"):
            return
        super().keyPressEvent(e)


def open_policy(parent=None) -> None:
    """Прочитать политику внутри приложения (из Настроек)."""
    PolicyDialog(parent, consent=False).exec()


def notice_text() -> str:
    return tr("T-Hub отправляет статистику использования: версию, запуски, какие функции используются, "
              "округлённые объёмы и типы ошибок. Ваши файлы и данные Telegram никуда не отправляются. "
              "Для защиты от злоупотреблений сервер хранит IP-адрес 90 дней. Статистику можно выключить, "
              "а данные — удалить в Настройках.")


def maybe_show_notice(parent) -> str | None:
    """Первый запуск (или новая редакция политики): принять или отклонить.

    Возвращает "accept" / "decline", None — окно не нужно или закрыто без выбора (покажется в следующий раз).
    """
    if telemetry.consented() is not None:
        return None
    d = PolicyDialog(parent, consent=True)
    d.exec()
    choice = d.result_value if d.result_value in ("accept", "decline") else None
    if choice:
        telemetry.set_consent(choice == "accept")
    return choice


def forget_my_data(parent) -> None:
    """Удалить с сервера все данные этой установки (события, IP-адреса, отчёты)."""
    if dialogs.question(parent, tr("Удалить мои данные с сервера?"),
                        tr("С сервера статистики будут удалены все события, IP-адреса и отчёты этого "
                           "компьютера. Ваши проекты и файлы в Telegram это не затронет.")) != dialogs.QMessageBox.Yes:
        return
    from .ads import run_bg

    def done(res, err):
        if err:
            dialogs.warning(parent, tr("Не удалось удалить данные"), str(err))
            return
        dialogs.information(parent, tr("Данные удалены"),
                            tr("Данные этого компьютера удалены с сервера. Если статистика включена, "
                               "новые события будут собираться заново — её можно выключить выше."))

    run_bg(telemetry.forget, done)
