"""Обновление из приложения: предложение, загрузка с прогрессом, перезапуск и окно «Что нового».

Сама логика (скачать, сверить SHA-256, распаковать, заменить файлы) — в tgvc/updater.py.
"""

import threading

from PySide6.QtCore import QObject, QSize, Qt, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import QApplication, QProgressBar, QPushButton, QTextBrowser

from .. import __version__, config, updater
from ..i18n import tr
from . import dialogs, theme
from .painting import icon

RELEASES_URL = "https://github.com/mcmcmax437/T-Hub/releases/latest"


def _mb(n: int) -> str:
    return f"{n / 1024 / 1024:.1f}"


def update_button(on_click) -> QPushButton:
    """Зелёная кнопка «Обновить до X» (главное окно и окно входа); скрыта, пока нет новой версии."""
    b = QPushButton()
    b.setObjectName("updateButton")
    b.setIcon(icon("download", "#ffffff", 18))
    b.setIconSize(QSize(18, 18))
    b.setCursor(Qt.PointingHandCursor)
    b.setMinimumHeight(38)
    b.setAutoDefault(False)
    b.setStyleSheet(
        f"QPushButton#updateButton {{ background: {theme.GREEN}; color: #ffffff; border: none; "
        f"border-radius: 8px; text-align: left; padding: 0 12px; font-weight: 600; }}"
        f"QPushButton#updateButton:hover {{ background: {QColor(theme.GREEN).lighter(112).name()}; }}")
    b.clicked.connect(on_click)
    b.setVisible(False)
    return b


def show_on_button(b: QPushButton, info: dict) -> None:
    b.setText("  " + tr("Обновить до {v}", v=info.get("latest_version")))
    b.setToolTip(tr("Вышла новая версия T-Hub — скачать и установить"))
    b.setVisible(True)


class _Signals(QObject):
    progress = Signal(int, int)
    retry = Signal()
    done = Signal(object, object)   # (папка с новыми файлами, ошибка)


class UpdateDialog(dialogs.StyledDialog):
    """Загрузка обновления → «Перезапустить сейчас»."""

    def __init__(self, parent, info: dict, worker=None):
        super().__init__(parent, tr("Обновление T-Hub"), "download",
                         tr("Загрузка версии {v}…", v=info.get("latest_version")))
        self.intro = self.body.itemAt(1).widget()   # текст под заголовком — меняется по ходу
        self.info, self.worker = info, worker
        self.new_dir = None
        self.cancel = threading.Event()
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(6)
        self.bar.setRange(0, 0)
        self.add_widget(self.bar)
        self.status = self.add_text("")
        self.btn_cancel = self.add_button(tr("Отмена"), "cancel")
        self.btn_restart = self.add_button(tr("Перезапустить сейчас"), "restart", "accent")
        self.btn_restart.setVisible(False)
        self.btn_restart.clicked.disconnect()
        self.btn_restart.clicked.connect(self._restart)
        self.sig = _Signals()
        self.sig.progress.connect(self._progress)
        self.sig.done.connect(self._done)
        self.sig.retry.connect(lambda: self.status.setText(tr("Связь прервалась — загрузка продолжится сама…")))
        self.btn_retry = self.add_button(tr("Повторить"), "retry", "accent")
        self.btn_retry.clicked.disconnect()
        self.btn_retry.clicked.connect(self._start)
        self._start()

    def _start(self):
        """Начать загрузку или продолжить её с места обрыва."""
        self.btn_retry.setVisible(False)
        self.bar.setRange(0, 0)
        self.intro.setText(tr("Загрузка версии {v}…", v=self.info.get("latest_version")))
        self.status.setText("")
        self.btn_cancel.setText(tr("Отмена"))
        threading.Thread(target=self._work, daemon=True).start()

    def _work(self):
        try:
            z = updater.download(self.info, lambda d, t: self.sig.progress.emit(d, t), self.cancel,
                                 self.sig.retry.emit)
            self.sig.done.emit(updater.extract(z), None)
        except Exception as e:  # noqa: BLE001
            self.sig.done.emit(None, e)

    def _progress(self, done: int, total: int):
        if total:
            self.bar.setRange(0, 1000)
            self.bar.setValue(int(done * 1000 / total))
            self.status.setText(tr("{done} из {total} МБ", done=_mb(done), total=_mb(total)))
        else:
            self.status.setText(tr("{done} МБ", done=_mb(done)))

    def _done(self, new_dir, err):
        if isinstance(err, updater.Cancelled):
            return
        if err is not None:
            self.bar.setRange(0, 1)
            self.bar.setValue(0)
            self.intro.setText(tr("Не удалось загрузить обновление."))
            self.status.setText(tr("Нет связи с сервером загрузки. Скачанное сохранено — нажмите «Повторить», "
                                   "и загрузка продолжится с этого места.")
                                if isinstance(err, updater.ConnectionLost) else str(err))
            self.btn_retry.setVisible(True)
            self.btn_retry.setFocus()
            self.btn_cancel.setText(tr("Закрыть"))
            return
        self.new_dir = new_dir
        self.bar.setRange(0, 1)
        self.bar.setValue(1)
        self.intro.setText(
            tr("Версия {v} загружена и проверена. Приложение закроется, обновится и откроется снова.",
               v=self.info.get("latest_version")))
        self.status.setText("")
        self.btn_cancel.setText(tr("Позже"))
        self.btn_restart.setVisible(True)
        self.btn_restart.setFocus()

    def _restart(self):
        if self.worker is not None and not self.worker.idle:  # idle — свойство Worker, не метод
            dialogs.information(self, tr("Подождите"),
                                tr("Сейчас идёт работа с Telegram. Перезапустите после её завершения."))
            return
        try:
            updater.launch_install(self.new_dir, self.info)
        except Exception as e:  # noqa: BLE001
            dialogs.warning(self, tr("Не удалось установить обновление"), str(e))
            return
        self.result_value = "restart"
        self.accept()
        win = self.parent().window() if self.parent() else None
        if win is not None:
            win.close()
        QApplication.quit()

    def reject(self):
        self.cancel.set()
        super().reject()


def start_update(parent, info: dict, worker=None) -> None:
    """Кнопка «Обновить»: обновиться в приложении, а где это невозможно — открыть страницу релиза."""
    ok, _ = updater.can_self_update()
    if ok:
        try:
            updater.check_info(info)
        except updater.UpdateError:
            ok = False
    if not ok:
        QDesktopServices.openUrl(QUrl(info.get("release_page") or RELEASES_URL))
        return
    UpdateDialog(parent, info, worker).exec()


def offer_once(parent, info: dict, worker=None) -> None:
    """Окно «Доступна новая версия» — один раз на каждую версию; дальше напоминает зелёная кнопка."""
    v = str(info.get("latest_version") or "")
    if not v or config.load_config().get("update_offered") == v:
        return
    config.update_config({"update_offered": v})
    d = dialogs.StyledDialog(parent, tr("Доступна новая версия T-Hub"), "download",
                             tr("Вышла версия {new}, у вас — {cur}. Обновите приложение: в новой версии "
                                "исправления и актуальная политика конфиденциальности.", new=v, cur=__version__))
    d.add_button(tr("Позже"), "later")
    d.add_button(tr("Обновить"), "update", "accent").setFocus()
    d.exec()
    if d.result_value == "update":
        start_update(parent, info, worker)


def show_finished(parent) -> None:
    """Первый запуск после обновления: «Что нового» или сообщение о неудаче."""
    res = updater.finished_update()
    if not res:
        return
    if not res["ok"]:
        log = ""
        try:
            log = updater.log_path().read_text("utf-8-sig")[-1500:]
        except OSError:
            pass
        dialogs.warning(parent, tr("Не удалось обновить T-Hub"),
                        tr("Осталась версия {cur}. Попробуйте ещё раз или скачайте новую версию со страницы "
                           "релиза.", cur=__version__) + ("\n\n" + log if log else ""))
        return
    d = dialogs.StyledDialog(parent, tr("T-Hub обновлён до версии {v}", v=__version__), "info",
                             tr("Что нового:"))
    d.setMinimumWidth(620)
    notes = QTextBrowser()
    notes.setOpenExternalLinks(True)
    notes.setMinimumHeight(260)
    notes.setMarkdown(res.get("notes") or tr("Исправления и улучшения."))
    d.add_widget(notes)
    d.add_button(tr("Отлично"), "ok", "accent").setFocus()
    d.exec()
