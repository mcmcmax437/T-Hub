"""Точка входа графического приложения."""

import os
import sys

from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox, QStyleFactory

from .. import config
from ..keys import has_local_key
from ..remote import is_local_backend
from .common import APP_NAME, friendly_error
from .login import LoginDialog
from .main_window import MainWindow
from .worker import Worker


def _needs_login() -> bool:
    if not has_local_key():
        return True
    if is_local_backend():
        return False
    cfg = config.load_config()
    return not (cfg.get("api_id") and cfg.get("api_hash"))


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    if "windows11" in [s.lower() for s in QStyleFactory.keys()]:
        app.setStyle("windows11")  # нативный вид Windows 11, светлая/тёмная тема как в системе
    font = QFont("Segoe UI Variable Text")
    font.setPointSizeF(10)
    app.setFont(font)
    icon_path = os.path.join(os.path.dirname(__file__), "icon.png")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    worker = Worker()
    win = MainWindow(worker)

    def login() -> bool:
        dlg = LoginDialog(worker, win if win.isVisible() else None)
        if dlg.exec() != QDialog.Accepted:
            return False
        if dlg.account:
            win.set_account(dlg.account["name"])
        return True

    def check_session():
        def err(e):
            name = type(e).__name__
            if name in ("NotLoggedIn", "AuthKeyUnregisteredError", "SessionRevokedError"):
                if not login():
                    app.quit()
            else:
                win.set_account("нет связи с Telegram")
                win.statusBar().showMessage(friendly_error(e), 10000)

        worker.submit(lambda: worker.remote().me(), lambda me: win.set_account(me["name"]), err)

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
            win.set_account("…")
            if not login():
                app.quit()

        worker.submit(fn, done, lambda e: (QMessageBox.warning(win, "Ошибка", friendly_error(e)), done()),
                      "Выход…")

    win.logout_requested.connect(logout)

    if _needs_login():
        if not login():
            return 0
        win.show()
    else:
        win.show()
        check_session()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
