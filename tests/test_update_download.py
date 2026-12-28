"""Загрузка обновления при плохой связи: обрывы, докачка, отмена. Запуск: python tests/test_update_download.py"""
import hashlib, http.server, os, re, sys, tempfile, threading
from pathlib import Path
BASE = Path(tempfile.mkdtemp(prefix="thub-dl-"))
os.environ["TGVC_HOME"] = str(BASE / "home")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tgvc import updater

DATA = os.urandom(3_000_000)
updater.work_dir = lambda: BASE / "work"
updater.RETRY_WAITS = (0.05,) * 3
srv = {"ranges": True, "cut": 700_000, "down": False, "sent": 0, "requests": 0}


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        srv["requests"] += 1
        if srv["down"]:
            self.connection.close(); return
        start = 0
        m = re.match(r"bytes=(\d+)-", self.headers.get("Range") or "")
        if m and srv["ranges"]:
            start = int(m.group(1)); self.send_response(206)
        else:
            self.send_response(200)
        body = DATA[start:]
        self.send_header("Content-Length", str(len(body))); self.end_headers()
        part = body[:srv["cut"]] if srv["cut"] else body   # обрыв посреди файла
        srv["sent"] += len(part); self.wfile.write(part); self.wfile.flush(); self.close_connection = True


httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
updater.ALLOWED_PREFIX = f"http://127.0.0.1:{httpd.server_port}/"
info = {"latest_version": "9", "download_url": updater.ALLOWED_PREFIX + "a.zip", "download_size": len(DATA),
        "download_sha256": hashlib.sha256(DATA).hexdigest()}
part = lambda: list((BASE / "work").glob("*.part"))

retries, prog = [], []
z = updater.download(info, lambda d, t: prog.append((d, t)), on_retry=lambda: retries.append(1))
assert z.read_bytes() == DATA and len(retries) == 4 and prog[-1] == (len(DATA), len(DATA))
assert srv["sent"] == len(DATA), "после обрыва скачанное не запрашивается заново"

srv.update(cut=700_000, sent=0)
def die(d, t):
    if d >= 700_000: srv["down"] = True
try: updater.download(info, die); raise AssertionError
except updater.ConnectionLost: pass
kept = part()[0].stat().st_size
assert kept >= 700_000
srv.update(down=False, cut=0, sent=0)   # «Повторить»: продолжение с места обрыва
assert updater.download(info).read_bytes() == DATA and srv["sent"] == len(DATA) - kept

part_file = BASE / "work" / f"{info['download_sha256'][:16]}.part"
part_file.write_bytes(DATA[:1000]); srv.update(ranges=False)   # сервер без докачки — файл заново, но верный
assert updater.download(info).read_bytes() == DATA
srv.update(ranges=True)
part_file.write_bytes(b"x" * 1000)      # испорченный кусок не ставится
try: updater.download(info); raise AssertionError
except updater.UpdateError as e: assert "checksum" in str(e) and not part()
ev = threading.Event(); srv["down"] = True
updater.RETRY_WAITS = (60,) * 3
threading.Timer(0.5, ev.set).start()
try: updater.download(info, cancel=ev); raise AssertionError
except updater.Cancelled: pass
print("ЗАГРУЗКА ОБНОВЛЕНИЯ: ВСЕ ТЕСТЫ ПРОЙДЕНЫ")
