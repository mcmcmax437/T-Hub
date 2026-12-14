"""Точка входа графического приложения."""

import os
import shutil
import sys

from PySide6.QtCore import QLibraryInfo, QLocale, QProcess, QSettings, QTimer, QTranslator
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

from .. import config, i18n
from ..i18n import tr
from ..keys import encryption_on, has_local_key
from ..remote import is_local_backend
from . import dialogs, theme
from .common import APP_NAME, friendly_error
from .login import LoginDialog
from .main_window import MainWindow
from .worker import Worker


def _needs_login() -> bool:
    if not has_local_key() and encryption_on():  # без шифрования ключ не нужен
        return True
    if is_local_backend():
        return False
    from ..app_credentials import get_api
    return get_api() is None


def _prepare_process() -> None:
    # В оконном режиме (pythonw / .exe) у процесса нет консоли: sys.stdout = None,
    # и любой print упал бы. Пишем вывод и ошибки в журнал ~/.tgvc/tgvc-gui.log.
    from .. import applog
    applog.setup()  # журнал с метками времени и перехватом падений — для отчётов о проблемах
    if sys.stdout is None or sys.stderr is None:
        log = open(applog.path(), "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or log
        sys.stderr = sys.stderr or log
    if sys.platform == "win32":
        try:  # своя иконка и группа на панели задач, а не иконка Python
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("T-Hub.Desktop")
        except Exception:
            pass


def restart(app, win) -> None:
    """Запускает новый экземпляр приложения и закрывает текущий."""
    if getattr(sys, "frozen", False):
        QProcess.startDetached(sys.executable, sys.argv[1:])
    else:
        QProcess.startDetached(sys.executable, ["-m", "tgvc.gui.app"])
    if win is not None:
        win.close()
    app.quit()


def wipe_app_data() -> None:
    """Удаляет настройки, сессию, ключ и кеш (кроме открытого журнала). Папки проектов не трогает."""
    log = config.home() / "tgvc-gui.log"
    for child in config.home().iterdir():
        if child == log:
            continue
        if child.is_dir():
            shutil.rmtree(child, ignore_errors=True)
        else:
            try:
                child.unlink()
            except OSError:
                pass
    QSettings("TGVC", "TGVC").clear()


def _install_qt_translation(app) -> None:
    """Стандартные тексты Qt (контекстное меню полей ввода и т. п.) на языке приложения."""
    QLocale.setDefault(QLocale(i18n.current))
    if i18n.current == "en":
        return
    tr_ = QTranslator(app)
    if tr_.load(f"qtbase_{i18n.current}", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(tr_)


def main() -> int:
    _prepare_process()
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    _install_qt_translation(app)
    theme.apply(app)
    icon_path = os.path.join(os.path.dirname(__file__), "icon.png")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    from .. import winshell
    winshell.register_in_background()  # ярлык в «Пуске» и поиск по «thub» (только в собранной программе)

    worker = Worker()
    # Главное окно создаётся, только когда оно нужно (после входа): пока открыто окно входа, его нет,
    # и смене темы не приходится перекрашивать большое скрытое окно (~0,4 с задержки).
    win = None
    started_with = (theme.current, i18n.current)  # в этих теме и языке собраны цвета и тексты модулей

    def main_window() -> MainWindow:
        nonlocal win
        if win is None:
            win = MainWindow(worker)
            win.logout_requested.connect(logout)
            win.reset_requested.connect(reset)
            win.restart_requested.connect(lambda: restart(app, win))
            win.theme_changed.connect(change_theme)
        return win

    def change_theme():
        """Новая тема без перезапуска — окно перекрашивается на месте с плавным переходом."""
        nonlocal started_with
        if win is not None:
            win.apply_theme()
            started_with = (theme.current, i18n.current)

    def login() -> bool:
        dlg = LoginDialog(worker, win if win is not None and win.isVisible() else None)
        accepted = dlg.exec() == QDialog.Accepted
        if accepted and (theme.current, i18n.current) != started_with:
            # тему или язык сменили в окне входа (оно перестроилось сразу), а главное окно
            # и цвета/тексты модулей созданы при запуске — перезапуск после входа обновит всё
            restart(app, win)
            return False
        if not accepted:
            return False
        if dlg.account:
            main_window().set_account(dlg.account["name"], True, dlg.account.get("username"))
        return True

    def check_session():
        def err(e):
            name = type(e).__name__
            if name in ("NotLoggedIn", "AuthKeyUnregisteredError", "SessionRevokedError"):
                if not login():
                    app.quit()
            else:
                win.set_account("Telegram", connected=False)
                win.show_message(friendly_error(e), 15000)

        worker.submit(lambda: worker.remote().me(), lambda me: win.set_account(me["name"], True, me.get("username")), err)

    def logout():
        def fn():
            r = worker.remote()
            if hasattr(r, "log_out"):
                r.log_out()
            worker.reset_remote()

        def done(_=None):
            try:
                os.remove(config.key_path())
            except OSError:
                pass
            win.set_account("Telegram", connected=None)
            if not login():
                app.quit()

        worker.submit(fn, done, lambda e: (dialogs.warning(win, tr("Ошибка"), friendly_error(e)), done()),
                      tr("Выход…"))

    def reset():
        def fn():
            try:
                r = worker.remote()
                if hasattr(r, "log_out"):
                    r.log_out()
            except Exception:  # noqa: BLE001 — нет связи: сессия всё равно будет удалена с диска
                pass
            finally:
                worker.reset_remote()

        def done(_=None):
            wipe_app_data()
            restart(app, win)

        worker.submit(fn, done, lambda e: done(), tr("Сброс данных…"))

    from . import privacy

    def maybe_show_notice(w):
        """Политика конфиденциальности при первом запуске: принять / отклонить (отказ выключает статистику)."""
        def sync(choice):
            if choice == "decline" and getattr(w, "settings", None):
                w.settings.telemetry_sw.setChecked(False)
        sync(privacy.maybe_show_notice(w))

    def check_online(w):
        """Новая редакция политики на сервере и новая версия приложения — в фоне, тихо без сети."""
        from . import update_ui

        def got_update(info):
            w.set_update(info)                     # зелёная кнопка «Обновить» в боковой панели
            update_ui.offer_once(w, info, worker)  # окно — один раз на версию

        privacy.check_online(w, lambda c: c == "decline" and getattr(w, "settings", None)
                             and w.settings.telemetry_sw.setChecked(False), got_update)

    def after_start(w):
        from .update_ui import show_finished
        show_finished(w)          # только что обновились — «Что нового» (или почему не вышло)
        maybe_show_notice(w)

    if _needs_login():
        if not login():
            return 0
        main_window().show()
        QTimer.singleShot(400, lambda: (after_start(win), check_online(win)))
    else:
        main_window().show()
        check_session()
        from .encryption import ask_once  # входили раньше, чем появился выбор, — спросить один раз
        win.check_license()
        QTimer.singleShot(400, lambda: (after_start(win), ask_once(win, worker), check_online(win)))
    _start_telemetry(app)
    return app.exec()


def _start_telemetry(app) -> None:
    """Статистика использования: запуск/длительность сессии (выключается в Настройках)."""
    from .. import monetization, telemetry
    try:
        telemetry.start_session(encrypted=encryption_on(), pro=monetization.is_pro(),
                                projects=telemetry.bucket_count(len(config.known_projects())))
    except Exception:  # noqa: BLE001 — статистика никогда не мешает работе
        return
    app.aboutToQuit.connect(telemetry.end_session)


if __name__ == "__main__":
    raise SystemExit(main())
