"""Вход: проекты не видны без подтверждённого входа, сбой Telegram не считается выходом.
Запуск: python tests/test_login_window.py [сценарий]"""
import asyncio, os, subprocess, sys, tempfile, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
SCENARIOS = ("rules", "ok", "slow_lost", "offline", "offline_signed_out", "offline_button", "lost_later")
if len(sys.argv) < 2:
    ps = [(s, subprocess.Popen([sys.executable, __file__, s], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "PYTHONIOENCODING": "utf-8"})) for s in SCENARIOS]
    bad = 0
    for s, p in ps:
        out = p.communicate(timeout=90)[0].decode("utf-8", "replace")
        print("OK  " if p.returncode == 0 else "FAIL", s); bad += p.returncode != 0
        if p.returncode: print(out[-2500:])
    print("ОКНО ВХОДА: ВСЕ ТЕСТЫ ПРОЙДЕНЫ" if not bad else "ЕСТЬ ОШИБКИ"); sys.exit(bool(bad))

name = sys.argv[1]
import faulthandler; faulthandler.dump_traceback_later(25, exit=True)   # зависание — упасть со стеком
BASE = Path(tempfile.mkdtemp(prefix="thub-login-"))
os.environ.update(TGVC_HOME=str(BASE / "home"), TGVC_REMOTE="local:" + str(BASE / "saved"))
sys.path.insert(0, str(ROOT))
from tgvc import config
from tgvc.errors import SessionLost, is_session_lost

if name == "rules":   # какие ответы Telegram — выход, а какие — временный сбой
    from telethon import errors as E
    from tgvc.remote import telegram as T
    class Session: auth_key = "old"
    class Client:
        answers, made = [], 0
        def __init__(self, where, *a, **k): self.where = where; self.session = Session(); Client.made += 1
        def connect(self): pass
        disconnect = connect
        def __call__(self, req):
            a = Client.answers.pop(0) if Client.answers else None
            if isinstance(a, Exception): raise a
            return a
    T.TelegramRemote._ask = staticmethod(lambda c, req: c(req)); T.TelegramRemote._connect = staticmethod(lambda c: c.connect())
    T.TelegramClient = Client; T.time.sleep = lambda s: None
    def opened(*answers, auth=True):
        Client.answers = list(answers); Client.made = 0
        try: return T.TelegramRemote(1, "x", "s", require_auth=auth)
        except Exception as e: return e
    def ask(client, req):   # «молчание» сервера; временный клиент (session=None) — проверка связи
        if client.where is None:
            if not Client.net: raise ConnectionError("no net")
            return None
        return client(req)
    T.TelegramRemote._ask = staticmethod(ask); T.TelegramRemote._connect = staticmethod(lambda c: c.connect()); Client.net = True; TO = asyncio.TimeoutError
    assert isinstance(opened(TO(), None), T.TelegramRemote), "один медленный ответ — не выход"
    r = opened(TO(), TO(), TO()); assert isinstance(r, SessionLost) and r.dead_key, "молчит только на старый ключ"
    Client.net = False
    r = opened(TO(), TO(), TO()); assert isinstance(r, ConnectionError) and not is_session_lost(r), "нет сети — не выход"
    Client.net = True
    assert isinstance(opened(None), T.TelegramRemote)
    r = opened(E.AuthKeyUnregisteredError(None)); assert isinstance(r, SessionLost) and not r.dead_key and r.__cause__
    r = opened(E.AuthKeyDuplicatedError(None)); assert isinstance(r, SessionLost) and r.dead_key
    assert isinstance(opened(E.AuthKeyNotFound(), None), T.TelegramRemote), "временный отказ ключа — не выход"
    assert isinstance(opened(*[E.AuthKeyNotFound() for _ in range(3)]), SessionLost)
    for e in (E.RpcCallFailError(None), E.FloodWaitError(None, 5), ConnectionError("x")):
        r = opened(e); assert r is e and not is_session_lost(r), "сбой сервера — не выход"
    r = opened(auth=False); Client.answers = [E.AuthKeyDuplicatedError(None)]
    assert r.is_authorized() is False and Client.made >= 2, "для входа нужен новый ключ"
    sys.exit(0)

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QDialog
from tgvc import accounts
from tgvc.keys import set_encryption
from tgvc.gui import app as G, connecting, encryption, privacy, update_ui, worker as W
from tgvc.remote.local import LocalRemote
set_encryption(False)
config.update_config({"language": "en", "theme": "dark", "telemetry": False, "account_id": "" if name == "offline_signed_out" else "7"})
privacy.maybe_show_notice = lambda w: None; privacy.check_online = lambda *a: None
encryption.ask_once = lambda *a: None; update_ui.show_finished = lambda w: None
G._start_telemetry = lambda a: None; G._prepare_process = lambda: None
qapp = QApplication(sys.argv)   # таймеры ниже требуют готового приложения
G.QApplication = type("Q", (), {"__new__": lambda cls, *a: qapp, "activeModalWidget": staticmethod(QApplication.activeModalWidget)})
connecting.SHOW_AFTER_MS, connecting.OFFLINE_AFTER_MS = 200, 800
class R(LocalRemote):
    ttl = 7
    def me(self): return {"id": 7, "name": "U", "username": "u"}
    def login_ttl(self): return self.ttl
    def set_login_ttl(self, d): R.ttl = d; return d
good, st = R(str(BASE / "saved")), {"answer": None, "logins": 0, "early": False}
wins, waits = [], []
def remote(self):
    if name in ("slow_lost", "offline_button") and not st["logins"]: time.sleep(2)
    if st["answer"]: raise st["answer"]
    return good
W.Worker.remote = remote
st["answer"] = {"slow_lost": SessionLost(), "offline": ConnectionError("no net"),
                "offline_signed_out": ConnectionError("no net")}.get(name)
class MW(G.MainWindow):
    def __init__(self, *a): super().__init__(*a); wins.append(self)
    def showEvent(self, e):
        super().showEvent(e)
        if name in ("slow_lost", "offline_signed_out") and not st["logins"]: st["early"] = True
G.MainWindow = MW
class CW(connecting.ConnectingWindow):
    def __init__(self): super().__init__(); waits.append(self); self.was = False
    def showEvent(self, e): super().showEvent(e); self.was = True
connecting.ConnectingWindow = CW
class L(QDialog):
    def __init__(s, w, parent=None):
        super().__init__(parent); s.account = None; QTimer.singleShot(600, s.go)
    def go(s):
        st["hidden_in_login"] = not wins or not wins[0].isVisible()
        st["logins"] += 1; st["answer"] = None; s.account = accounts.sign_in(good); s.accept()
G.LoginDialog = L
done = {}
def check():
    done.update(vis=wins[0].isVisible(), state=wins[0]._account[1], ttl=wins[0].settings.ttl.currentData(), conn=waits[0].isVisible())
    if name == "ok":
        s = wins[0].settings; done["msg"] = wins[0].msg_label.text()
        s.ttl.setCurrentIndex(s.ttl.findData(365)); s._ttl_chosen()
    QTimer.singleShot(500, QApplication.quit)
if name == "offline_button":
    QTimer.singleShot(1800, lambda: (done.update(offered=not waits[0].btn.isHidden()), waits[0].btn.click(), done.update(shown=wins[0].isVisible())))
if name == "lost_later":
    def later():
        st["answer"] = SessionLost(); wins[0].worker.submit(lambda: wins[0].worker.remote(), None, lambda e: None)
    QTimer.singleShot(1500, later)
QTimer.singleShot(5500, check)
G.main()
assert done["vis"] and not done["conn"], done
if name == "ok": assert done["state"] is True and not st["logins"] and done["ttl"] == 7 and "7" in done["msg"] and R.ttl == 365, done
if name == "slow_lost": assert waits[0].was and not st["early"] and st["logins"] == 1 and done["state"] is True, (st, done)
if name == "offline": assert done["state"] is False and not st["logins"], done
if name == "offline_signed_out": assert not st["early"] and st["logins"] == 1, (st, done)
if name == "offline_button": assert done["offered"] and done["shown"] and done["state"] is True, done
if name == "lost_later": assert st["logins"] == 1 and st["hidden_in_login"], (st, done)
sys.stdout.flush(); os._exit(0)
