"""Отчёты о проблемах: приём от приложения, хранение и доставка администратору через бота."""

import base64
import gzip
import json
import os
import re
import secrets
import time
import urllib.request
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import admin_auth

MAX_BODY = 4000
MAX_LOG = 512 * 1024          # журнал после распаковки
PER_HOUR_INSTALL = 3
RETENTION_DAYS = int(os.environ.get("REPORT_RETENTION_DAYS", "180"))
RE_ID = re.compile(r"^[0-9a-f]{32}$")

_by_install: dict[str, deque] = defaultdict(deque)


class Bad(Exception):
    def __init__(self, status: int, reason: str):
        super().__init__(reason)
        self.status, self.reason = status, reason


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def _fmt(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def _install_ok(iid: str) -> bool:
    now = time.monotonic()
    q = _by_install[iid]
    while q and now - q[0] > 3600:
        q.popleft()
    if len(q) >= PER_HOUR_INSTALL:
        return False
    q.append(now)
    if len(_by_install) > 20000:
        _by_install.clear()
    return True


def validate(p: dict) -> dict:
    iid = str(p.get("install_id", ""))
    if not RE_ID.match(iid):
        raise Bad(400, "bad install_id")
    body = str(p.get("text", "")).strip()
    if not body or len(body) > MAX_BODY:
        raise Bad(400, "text required (up to 4000 chars)")
    log_gz = None
    if p.get("log"):
        try:
            raw = base64.b64decode(str(p["log"]), validate=True)
            text = gzip.decompress(raw)[:MAX_LOG + 1]
        except Exception:  # noqa: BLE001
            raise Bad(400, "bad log")
        if len(text) > MAX_LOG:
            raise Bad(413, "log too large")
        log_gz = gzip.compress(text)
    if not _install_ok(iid):
        raise Bad(429, "too many reports")
    return {"install_id": iid, "app_version": str(p.get("app_version", ""))[:20], "os": str(p.get("os", ""))[:40],
            "lang": str(p.get("lang", ""))[:8], "body": body, "contact": str(p.get("contact", "")).strip()[:100],
            "context": str(p.get("context", "")).strip()[:2000] or None, "log_gz": log_gz}


def store(db, r: dict, country: str, ip: str | None = None) -> int:
    with db.conn() as c:
        with c.cursor() as cur:
            cur.execute("INSERT INTO reports (created, install_id, app_version, os, lang, country, body, contact, "
                        "context, log_gz, ip) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                        (_fmt(_now()), r["install_id"], r["app_version"], r["os"], r["lang"], country, r["body"],
                         r["contact"], r["context"], r["log_gz"], (ip or None) and ip[:45]))
            return cur.lastrowid


# ---- доставка ------------------------------------------------------------------------------------

def _send_document(chat_id: int, filename: str, data: bytes, caption: str = "") -> bool:
    tok = admin_auth.bot_token()
    if not tok:
        return False
    boundary = "thub" + secrets.token_hex(8)
    parts = []
    for k, v in (("chat_id", str(chat_id)), ("caption", caption[:1000])):
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="document"; filename="{filename}"\r\n'
                 f"Content-Type: text/plain; charset=utf-8\r\n\r\n".encode() + data + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    req = urllib.request.Request(f"https://api.telegram.org/bot{tok}/sendDocument", data=b"".join(parts),
                                 headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return bool(json.loads(resp.read()).get("ok"))
    except Exception:  # noqa: BLE001
        return False


def message_text(rid: int, row: dict) -> str:
    head = f"🐞 Отчёт о проблеме #{rid}\nT-Hub {row['app_version'] or '?'} · {row['os'] or '?'} · " \
           f"{row['lang'] or '?'} · {row['country'] or '--'}"
    if row.get("contact"):
        head += f"\nСвязь: {row['contact']}"
    text = f"{head}\n\n{row['body']}"
    if row.get("context"):
        text += f"\n\n— Ошибка в приложении —\n{row['context']}"
    return text[:4000]


def deliver(db, rid: int) -> bool:
    """Отправить отчёт администратору (текст + журнал файлом). True — доставлен."""
    if not admin_auth.admin_id() or not admin_auth.bot_token():
        return False
    with db.conn() as c:
        with c.cursor() as cur:
            cur.execute("SELECT app_version, os, lang, country, body, contact, context, log_gz FROM reports "
                        "WHERE id = %s", (rid,))
            r = cur.fetchone()
    if not r:
        return False
    row = dict(zip(("app_version", "os", "lang", "country", "body", "contact", "context", "log_gz"), r))
    if not admin_auth._api("sendMessage", chat_id=admin_auth.admin_id(), text=message_text(rid, row)):
        return False
    if row["log_gz"]:
        _send_document(admin_auth.admin_id(), f"t-hub-report-{rid}.log", gzip.decompress(bytes(row["log_gz"])),
                       f"Журнал к отчёту #{rid}")
    with db.conn() as c:
        with c.cursor() as cur:
            cur.execute("UPDATE reports SET sent = 1 WHERE id = %s", (rid,))
    return True


def retry_unsent(db, limit: int = 20) -> None:
    with db.conn() as c:
        with c.cursor() as cur:
            cur.execute("SELECT id FROM reports WHERE sent = 0 ORDER BY id LIMIT %s", (limit,))
            ids = [r[0] for r in cur.fetchall()]
    for rid in ids:
        if not deliver(db, rid):
            break  # Telegram недоступен — попробуем в следующий раз


def cleanup(db) -> None:
    with db.conn() as c:
        with c.cursor() as cur:
            cur.execute("DELETE FROM reports WHERE created < %s", (_fmt(_now() - timedelta(days=RETENTION_DAYS)),))
