"""Точка входа графического приложения."""

import os
import shutil
import sys

from PySide6.QtCore import QLibraryInfo, QLocale, QProcess, QSettings, QTimer, QTranslator
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

from .. import accounts, config, i18n
from ..errors import NotLoggedIn, is_session_lost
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
    win_account, win_projects = None, []  # для какого аккаунта и с какими проектами создано главное окно
    started_with = (theme.current, i18n.current)  # в этих теме и языке собраны цвета и тексты модулей

    def main_window() -> MainWindow:
        nonlocal win, win_account, win_projects
        if win is None:
            win_account, win_projects = config.load_config().get("account_id"), config.known_projects()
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

    def fits_account() -> bool:
        """После подтверждения входа: главное окно создано для этого аккаунта? Нет — перезапуск, чтобы от
        прежнего аккаунта в окне не осталось ничего (открытый проект, «Хранилище», очередь передач)."""
        nonlocal win_account, win_projects
        if win is None:
            return True
        now = config.load_config().get("account_id")
        if win_account == now:
            return True
        if win_account or set(win_projects) - set(config.known_projects()):
            restart(app, win)
            return False
        win_account, win_projects = now, config.known_projects()
        win.open_last()
        return True

    def login() -> bool:
        dlg = LoginDialog(worker, win if win is not None and win.isVisible() else None)
        accepted = dlg.exec() == QDialog.Accepted
        if accepted and (theme.current, i18n.current) != started_with:
            # тему или язык сменили в окне входа (оно перестроилось сразу), а главное окно
            # и цвета/тексты модулей созданы при запуске — перезапуск после входа обновит всё
            restart(app, win)
            return False
        if not accepted or not fits_account():
            return False
        if dlg.account:
            main_window().set_account(dlg.account["name"], True, dlg.account.get("username"))
        return True

    started = logging_in = False

    def show_main():
        """Показать главное окно; при первом показе — то, что делается после запуска."""
        nonlocal started
        main_window().show()
        if not started:
            started = True
            QTimer.singleShot(400, on_started)

    def login_again() -> None:
        """Вход не выполнен: проекты и файлы не видны, пока пользователь не войдёт."""
        nonlocal logging_in
        if logging_in:
            return
        logging_in = True
        accounts.sign_out()
        app.setQuitOnLastWindowClosed(False)  # иначе закрытие окна входа завершило бы программу
        win.set_account("Telegram", connected=None)  # заодно убирает раздел администратора
        win.hide()
        entered = login()
        logging_in = False
        if entered:
            show_main()
            app.setQuitOnLastWindowClosed(True)
        else:
            app.quit()

    def check_session():
        """Главное окно появляется, только когда Telegram подтвердил вход. Пока ответа нет — маленькое окно
        «Подключение…»: с папками на компьютере можно работать и без связи, если пользователь так решит."""
        from .connecting import ConnectingWindow
        app.setQuitOnLastWindowClosed(False)
        wait = ConnectingWindow()

        def offline():
            wait.finish()
            show_main()
            app.setQuitOnLastWindowClosed(True)

        wait.offline.connect(offline)
        wait.closed.connect(app.quit)

        def ok(me):
            wait.finish()
            if not fits_account():
                return
            win.set_account(me["name"], True, me.get("username"))
            show_main()
            app.setQuitOnLastWindowClosed(True)

        def err(e):
            wait.finish()
            # прошлый вход завершён, а новый не подтверждён — без связи проекты тоже не показываем
            if isinstance(e, NotLoggedIn) or is_session_lost(e) or config.load_config().get("account_id") == "":
                login_again()
                return
            show_main()
            app.setQuitOnLastWindowClosed(True)
            win.set_account("Telegram", connected=False)
            win.show_message(friendly_error(e), 15000)

        wait.show_later()
        worker.submit(lambda: accounts.sign_in(worker.remote()), ok, err)

    def session_lost():
        """Вход перестал действовать во время работы: закрыть открытые окна и показать вход."""
        if logging_in or win is None or not win.isVisible():
            return  # при запуске это обрабатывает check_session
        for _ in range(10):
            w = app.activeModalWidget()
            if w is None:
                break
            w.close()
        login_again()

    worker.bridge.logged_out.connect(session_lost)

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
            login_again()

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
        hidden = config.load_config().get("hidden_notice")
        if hidden:
            config.update_config(remove=["hidden_notice"])
            w.show_message(tr("Скрыты проекты другого аккаунта Telegram: {n}. Папки на месте.", n=hidden), 20000)
        show_finished(w)          # только что обновились — «Что нового» (или почему не вышло)
        maybe_show_notice(w)

    if _needs_login():
        if not login():
            return 0
        on_started = lambda: (after_start(win), check_online(win))
        show_main()
    else:
        from .encryption import ask_once  # входили раньше, чем появился выбор, — спросить один раз
        on_started = lambda: (after_start(win), ask_once(win, worker), check_online(win))
        main_window()
        check_session()
        win.check_license()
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
