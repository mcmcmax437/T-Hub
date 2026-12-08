"""Политика конфиденциальности: просмотр в приложении, принятие/отказ, новые редакции, удаление данных с сервера.

Текст — PRIVACY.md из корня репозитория (в exe кладётся рядом с этим модулем). Номер редакции — строка
«**Редакція / Version:** 1.0». При запуске приложение спрашивает у сервера (GET /v1/meta) текущую редакцию:
если она новее принятой — скачивает текст (GET /v1/privacy), сохраняет копию в папке данных и снова просит
«Принять» / «Отклонить». Так новую политику видят и те, кто ещё не обновил приложение; им же сервер сообщает
последнюю версию T-Hub — показываем предложение обновиться.

Пока по требуемой редакции нет выбора, статистика копится только локально и не отправляется
(telemetry.consented()). «Отклонить» выключает статистику; приложение работает как обычно.
"""

import os
import re

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QLabel, QPushButton, QTextBrowser

from .. import __version__, config, i18n, telemetry
from ..i18n import tr
from . import dialogs

PRIVACY_URL = "https://github.com/mcmcmax437/T-Hub/blob/main/PRIVACY.md"
RELEASES_URL = "https://github.com/mcmcmax437/T-Hub/releases/latest"
RE_VERSION = re.compile(r"\*\*Редакція / Version:\*\*\s*([0-9]+(?:\.[0-9]+)*)")
CACHE_NAME = "privacy_policy.md"   # последняя скачанная с сервера редакция

_asked = False   # окно согласия уже показывали в этом запуске — второй раз не навязываем


def _bundled_path() -> str | None:
    here = os.path.dirname(os.path.abspath(__file__))
    for p in (os.path.join(here, "PRIVACY.md"),                        # в собранном exe
              os.path.join(here, os.pardir, os.pardir, "PRIVACY.md")):  # из исходников
        if os.path.isfile(p):
            return p
    return None


def _read(p) -> str:
    try:
        with open(p, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def version_of(text: str) -> str | None:
    m = RE_VERSION.search(text or "")
    return m.group(1) if m else None


def load_policy() -> tuple[str | None, str]:
    """(редакция, текст) — самая новая из вшитой в приложение и скачанной с сервера."""
    best = (None, "")
    for text in (_read(_bundled_path()) if _bundled_path() else "", _read(config.home() / CACHE_NAME)):
        v = version_of(text)
        if text and (not best[1] or telemetry.version_key(v) > telemetry.version_key(best[0])):
            best = (v, text)
    return best


def bundled_version() -> str | None:
    p = _bundled_path()
    return version_of(_read(p)) if p else None


def policy_markdown(lang: str | None = None, md: str | None = None) -> str:
    """Раздел политики на языке интерфейса: украинский для uk/ru, английский для остальных."""
    if md is None:
        md = load_policy()[1]
    if not md:
        return ""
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

    consent=True — нужен выбор: «Принять» доступна сразу, «Отклонить» — только после прокрутки до конца.
    consent=False — просто чтение (из Настроек), кнопка «Закрыть».
    updated=True — это новая редакция: другой вводный текст.
    """

    def __init__(self, parent, consent: bool, text: str | None = None, updated: bool = False):
        intro = (updated_text() if updated else notice_text()) if consent else ""
        super().__init__(parent, tr("Политика конфиденциальности обновлена") if updated
                         else tr("Политика конфиденциальности"), "shield", intro)
        self.setMinimumWidth(720)
        self.setMaximumWidth(16777215)
        self.resize(780, 640)
        self.view = QTextBrowser()
        self.view.setOpenExternalLinks(True)
        self.view.setMinimumHeight(360)
        self.view.document().setDocumentMargin(10)
        md = policy_markdown(md=text)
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
    """Прочитать политику внутри приложения (из Настроек) — самую новую известную редакцию."""
    PolicyDialog(parent, consent=False).exec()


def notice_text() -> str:
    return tr("T-Hub отправляет статистику использования: версию, запуски, какие функции используются, "
              "округлённые объёмы и типы ошибок. Ваши файлы и данные Telegram никуда не отправляются. "
              "Для защиты от злоупотреблений сервер хранит IP-адрес 90 дней. Статистику можно выключить, "
              "а данные — удалить в Настройках.")


def updated_text() -> str:
    return tr("Мы обновили политику конфиденциальности. Прочитайте новую редакцию и примите её или отклоните — "
              "при отказе статистика выключится, приложение продолжит работать.")


def maybe_show_notice(parent, text: str | None = None, version: str | None = None,
                      updated: bool = False) -> str | None:
    """Спросить согласие, если по требуемой редакции ещё нет выбора.

    Без text — вшитая/сохранённая политика (первый запуск); с text — новая редакция с сервера.
    Возвращает "accept" / "decline", None — окно не нужно или закрыто без выбора (спросим в следующий раз).
    """
    global _asked
    if text is None:
        version, text = load_policy()
        telemetry.require_policy(bundled_version())
    telemetry.require_policy(version)
    if telemetry.consented() is not None:
        return None
    if telemetry.version_key(version) < telemetry.version_key(telemetry.policy_required()):
        return None  # нужная редакция ещё не скачана — спросим, когда будет текст
    if _asked:
        return None
    _asked = True
    d = PolicyDialog(parent, consent=True, text=text, updated=updated)
    d.exec()
    choice = d.result_value if d.result_value in ("accept", "decline") else None
    if choice:
        telemetry.set_consent(choice == "accept", version or telemetry.policy_required())
    return choice


# ---- проверка при запуске: новая редакция политики и новая версия приложения -------------------

def _fetch_online() -> dict:
    """В фоне: meta с сервера и, если редакция новее известной, её текст (сохраняется в папке данных)."""
    info = telemetry.fetch_meta()
    ver = info.get("policy_version")
    known = load_policy()[0]
    if ver and telemetry.version_key(ver) > telemetry.version_key(known):
        v, text = telemetry.fetch_policy()
        if text and version_of(text):
            _save_cache(text)
    return info


def _save_cache(text: str) -> None:
    path = config.home() / CACHE_NAME
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, "utf-8")
    os.replace(tmp, path)


def is_newer_app(latest: str | None) -> bool:
    return bool(latest) and telemetry.version_key(latest) > telemetry.version_key(__version__)


def check_online(parent, on_choice=None) -> None:
    """Спросить сервер о новой редакции политики и новой версии T-Hub (тихо, без сети — ничего)."""
    from .ads import run_bg

    def done(info, err):
        if err or not info:
            return
        had_consent = isinstance(config.load_config().get("privacy_consent"), dict)
        telemetry.require_policy(info.get("policy_version"))  # до ответа статистика не отправляется
        if telemetry.consented() is None:
            v, text = load_policy()
            choice = maybe_show_notice(parent, text, v, updated=had_consent)
            if choice and on_choice:
                on_choice(choice)
        if is_newer_app(info.get("latest_version")):
            show_update(parent, info)

    run_bg(_fetch_online, done)


def show_update(parent, info: dict) -> None:
    """Предложить скачать новую версию T-Hub (при каждом запуске, пока приложение не обновлено)."""
    d = dialogs.StyledDialog(parent, tr("Доступна новая версия T-Hub"), "info",
                             tr("Вышла версия {new}, у вас — {cur}. Обновите приложение: в новой версии "
                                "исправления и актуальная политика конфиденциальности.",
                                new=info.get("latest_version"), cur=__version__))
    d.add_button(tr("Позже"), "later")
    d.add_button(tr("Скачать"), "download", "accent").setFocus()
    d.exec()
    if d.result_value == "download":
        QDesktopServices.openUrl(QUrl(info.get("release_page") or RELEASES_URL))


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
