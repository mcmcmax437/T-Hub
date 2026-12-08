"""T-Hub Stats — приём анонимной статистики и выдача сводки админу.

POST /v1/events  — приложение присылает пачку событий (писать может любой, читать — нет)
GET  /v1/stats   — сводка, только администратору (Authorization: Bearer <токен сессии или ключ>)
GET  /v1/admin/hint, POST /v1/admin/challenge, POST /v1/admin/token — вход администратора
                    через его Telegram-аккаунт (см. admin_auth.py)
POST /v1/report  — отчёт о проблеме от пользователя (доставляется администратору через бота)
GET  /v1/health  — проверка, что сервис жив (для деплоя)

Личные данные не принимаются: только случайный ID установки, версии, язык, тема, названия
функций и округлённые объёмы. Страна определяется по IP. Сам IP хранится IP_RETENTION_DAYS (90)
дней отдельно (install_ips) — только для защиты от злоупотреблений, в сводке не используется.
POST /v1/forget удаляет все данные установки по её ID.
GET /v1/meta — редакция политики конфиденциальности и последняя версия T-Hub (проверка при запуске);
GET /v1/privacy — текст политики (PRIVACY.md) для повторного согласия без обновления приложения.
"""

import asyncio
import hashlib
import hmac
import json
import os
import re
import sys
import time
from collections import Counter, defaultdict, deque
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from fastapi import FastAPI, HTTPException, Request  # noqa: E402
from fastapi.concurrency import run_in_threadpool  # noqa: E402

import admin_auth  # noqa: E402
import meta  # noqa: E402
import reports  # noqa: E402
from db import DB  # noqa: E402
from settings import load_env  # noqa: E402

load_env()

MAX_BODY = 64 * 1024
MAX_EVENTS = 200
RATE = 30                 # запросов в минуту с одного адреса
RETENTION_DAYS = int(os.environ.get("RETENTION_DAYS", "365"))
IP_RETENTION_DAYS = int(os.environ.get("IP_RETENTION_DAYS", "90"))   # IP — только для защиты, см. PRIVACY.md

RE_ID = re.compile(r"^[0-9a-f]{32}$")
RE_NAME = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
RE_KEY = re.compile(r"^[a-z][a-z0-9_]{0,23}$")
SESSION_EVENTS = ("app_start", "session_end")
# какие свойства каких событий раскладывать по значениям в сводке
BREAKDOWN = {"push": ("size", "files", "mode", "rewrite"), "commit": ("files", "merge"),
             "app_start": ("encrypted", "pro", "projects"), "pull": ("conflicts",), "theme_switch": ("to",),
             "folder_filter": ("kind",), "folder_sort": ("key",), "autosync_toggle": ("on",)}


def db() -> DB:
    return DB(os.environ["DB_URL"])


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def _fmt(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


# ---- страна по IP (база DB-IP Country Lite, CC BY 4.0) ---------------------------------------

_geo = None


def country_of(ip: str) -> str:
    global _geo
    path = os.environ.get("GEOIP_DB")
    if not path or not ip:
        return "--"
    try:
        if _geo is None:
            import maxminddb
            _geo = maxminddb.open_database(path)
        rec = _geo.get(ip) or {}
        code = (rec.get("country") or {}).get("iso_code") or "--"
        return code[:2].upper()
    except Exception:  # noqa: BLE001 — без страны статистика всё равно полезна
        return "--"


def client_ip(request: Request) -> str:
    host = request.client.host if request.client else ""
    if host in ("127.0.0.1", "::1"):  # за nginx — настоящий адрес в заголовке
        return request.headers.get("x-real-ip") or host
    return host


# ---- ограничение частоты -----------------------------------------------------------------

_hits: dict[str, deque] = defaultdict(deque)


def rate_ok(ip: str) -> bool:
    now = time.monotonic()
    q = _hits[ip]
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= RATE:
        return False
    q.append(now)
    if len(_hits) > 50000:  # не копить память
        _hits.clear()
    return True


# ---- приём событий -------------------------------------------------------------------------

def _clean_props(p) -> dict:
    out = {}
    if not isinstance(p, dict):
        return out
    for k, v in list(p.items())[:12]:
        if not isinstance(k, str) or not RE_KEY.match(k):
            continue
        if isinstance(v, bool) or isinstance(v, int):
            out[k] = v
        elif isinstance(v, str):
            out[k] = v[:48]
    return out


def store(payload: dict, country: str) -> int:
    iid = str(payload.get("install_id", ""))
    if not RE_ID.match(iid):
        raise HTTPException(400, "bad install_id")
    events = payload.get("events")
    if not isinstance(events, list) or not events or len(events) > MAX_EVENTS:
        raise HTTPException(400, "bad events")
    ver = str(payload.get("app_version", ""))[:20]
    meta = (str(payload.get("os", ""))[:40], str(payload.get("lang", ""))[:8], str(payload.get("theme", ""))[:8])
    now = _now()
    rows = []
    for e in events:
        if not isinstance(e, dict) or not RE_NAME.match(str(e.get("name", ""))):
            continue
        ts = now
        if isinstance(e.get("ts"), (int, float)):
            t = datetime.fromtimestamp(e["ts"], timezone.utc).replace(tzinfo=None, microsecond=0)
            if now - timedelta(days=30) <= t <= now + timedelta(days=1):
                ts = min(t, now)
        num = e.get("num")
        num = int(num) if isinstance(num, (int, float)) and not isinstance(num, bool) and 0 <= num < 10**12 else None
        props = _clean_props(e.get("props"))
        rows.append((iid, e["name"], _fmt(ts), country, ver, json.dumps(props) if props else None, num))
    if not rows:
        raise HTTPException(400, "no valid events")
    d = db()
    with d.conn() as c:
        with c.cursor() as cur:
            first = min(r[2] for r in rows)
            cur.execute(d.upsert_install(), (iid, first, _fmt(now), country, ver, *meta))
            cur.executemany("INSERT INTO events (install_id, name, ts, country, app_version, props, num) "
                            "VALUES (%s, %s, %s, %s, %s, %s, %s)", rows)
    return len(rows)


# ---- сводка для админа ---------------------------------------------------------------------

def _session_ok(token_hash: str) -> bool:
    d = db()
    with d.conn() as c:
        with c.cursor() as cur:
            cur.execute("SELECT 1 FROM admin_sessions WHERE token_hash = %s AND expires > %s",
                        (token_hash, _fmt(_now())))
            return cur.fetchone() is not None


def check_admin(request: Request) -> None:
    """Токен сессии (выдан после подтверждения через Telegram) или аварийный ключ администратора."""
    auth = request.headers.get("authorization", "")
    key = auth[7:].strip() if auth.lower().startswith("bearer ") else ""
    if not key or len(key) > 200:
        raise HTTPException(401, "admin access required")
    got = hashlib.sha256(key.encode()).hexdigest()
    want = os.environ.get("ADMIN_KEY_SHA256", "")
    if want and hmac.compare_digest(got, want):
        return
    if not _session_ok(got):
        raise HTTPException(401, "admin access required")


def issue_session() -> dict:
    token = __import__("secrets").token_urlsafe(32)
    exp = _now() + timedelta(days=admin_auth.session_days())
    d = db()
    with d.conn() as c:
        with c.cursor() as cur:
            cur.execute("INSERT INTO admin_sessions (token_hash, created, expires) VALUES (%s, %s, %s)",
                        (admin_auth.token_hash(token), _fmt(_now()), _fmt(exp)))
    return {"token": token, "expires": int(exp.replace(tzinfo=timezone.utc).timestamp())}


def summary(days: int) -> dict:
    now = _now()
    since = _fmt(now - timedelta(days=days))
    d = db()
    out: dict = {"days": days, "generated": _fmt(now) + "Z"}
    with d.conn() as c:
        with c.cursor() as cur:
            def one(sql, *a):
                cur.execute(sql, a)
                r = cur.fetchone()
                return (r[0] if r else 0) or 0

            def rows(sql, *a):
                cur.execute(sql, a)
                return [list(r) for r in cur.fetchall()]

            out["installs_total"] = one("SELECT COUNT(*) FROM installs")
            out["installs_new"] = one("SELECT COUNT(*) FROM installs WHERE first_seen >= %s", since)
            for label, n in (("active_1d", 1), ("active_7d", 7), ("active_30d", 30), ("active_period", days)):
                out[label] = one("SELECT COUNT(DISTINCT install_id) FROM events WHERE ts >= %s",
                                 _fmt(now - timedelta(days=n)))
            launches = one("SELECT COUNT(*) FROM events WHERE name = 'app_start' AND ts >= %s", since)
            out["launches"] = launches
            act = out["active_period"] or 1
            out["launches_per_user_week"] = round(launches / act / max(days / 7, 1), 2)
            avg = one("SELECT AVG(num) FROM events WHERE name = 'session_end' AND num BETWEEN 1 AND 86400 "
                      "AND ts >= %s", since)
            out["avg_session_min"] = round(float(avg) / 60, 1) if avg else 0
            out["daily"] = [[str(r[0]), int(r[1]), int(r[2] or 0)] for r in rows(
                "SELECT DATE(ts) AS d, COUNT(DISTINCT install_id), SUM(CASE WHEN name = 'app_start' THEN 1 ELSE 0 END) "
                "FROM events WHERE ts >= %s GROUP BY DATE(ts) ORDER BY d", since)]
            out["countries"] = rows("SELECT country, COUNT(DISTINCT install_id) AS n FROM events WHERE ts >= %s "
                                    "GROUP BY country ORDER BY n DESC LIMIT 40", since)
            out["features"] = rows(
                "SELECT name, COUNT(*) AS n, COUNT(DISTINCT install_id) FROM events WHERE ts >= %s "
                "AND name NOT IN ('app_start', 'session_end', 'error') GROUP BY name ORDER BY n DESC LIMIT 60", since)
            for col in ("app_version", "os", "lang", "theme"):
                out[col] = rows(f"SELECT {col}, COUNT(*) AS n FROM installs WHERE last_seen >= %s "
                                f"GROUP BY {col} ORDER BY n DESC LIMIT 20", since)
            errors: Counter = Counter()
            for (p,) in rows("SELECT props FROM events WHERE name = 'error' AND ts >= %s LIMIT 20000", since):
                pr = json.loads(p) if p else {}
                errors[f"{pr.get('type', '?')} · {pr.get('where', '?')}"] += 1
            out["errors"] = errors.most_common(40)
            breakdown = {}
            for name, keys in BREAKDOWN.items():
                cnt = {k: Counter() for k in keys}
                for (p,) in rows("SELECT props FROM events WHERE name = %s AND ts >= %s LIMIT 50000", name, since):
                    pr = json.loads(p) if p else {}
                    for k in keys:
                        if k in pr:
                            cnt[k][str(pr[k])] += 1
                breakdown[name] = {k: v.most_common(12) for k, v in cnt.items() if v}
            out["breakdown"] = breakdown
    return out


def remember_ip(iid: str, ip: str) -> None:
    """IP установки — для защиты от злоупотреблений; срок хранения отсчитывается от последнего обращения."""
    if not RE_ID.match(iid) or not ip:
        return
    ip, now = ip[:45], _fmt(_now())
    d = db()
    with d.conn() as c:
        with c.cursor() as cur:
            cur.execute("UPDATE install_ips SET last_seen = %s WHERE install_id = %s AND ip = %s", (now, iid, ip))
            if cur.rowcount == 0:
                cur.execute("INSERT INTO install_ips (install_id, ip, first_seen, last_seen) VALUES (%s, %s, %s, %s)",
                            (iid, ip, now, now))


def forget(iid: str) -> dict:
    """Удалить все данные установки (право на удаление): события, установку, IP, отчёты."""
    out = {}
    d = db()
    with d.conn() as c:
        with c.cursor() as cur:
            for table in ("events", "install_ips", "reports", "installs"):
                cur.execute(f"DELETE FROM {table} WHERE install_id = %s", (iid,))
                out[table] = max(cur.rowcount, 0)
    return out


def cleanup() -> None:
    d = db()
    with d.conn() as c:
        with c.cursor() as cur:
            cur.execute("DELETE FROM events WHERE ts < %s", (_fmt(_now() - timedelta(days=RETENTION_DAYS)),))
            cur.execute("DELETE FROM admin_sessions WHERE expires < %s", (_fmt(_now()),))
            ip_cut = _fmt(_now() - timedelta(days=IP_RETENTION_DAYS))
            cur.execute("DELETE FROM install_ips WHERE last_seen < %s", (ip_cut,))
            cur.execute("UPDATE reports SET ip = NULL WHERE created < %s AND ip IS NOT NULL", (ip_cut,))
    reports.cleanup(d)


# ---- приложение ----------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(_app):
    async def loop():
        last_cleanup = 0.0
        while True:
            try:
                if time.time() - last_cleanup > 24 * 3600:
                    await run_in_threadpool(cleanup)
                    last_cleanup = time.time()
                await run_in_threadpool(reports.retry_unsent, db())  # недоставленные отчёты — раз в час
            except Exception:  # noqa: BLE001
                pass
            await asyncio.sleep(3600)
    task = asyncio.create_task(loop())
    yield
    task.cancel()


app = FastAPI(title="T-Hub Stats", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)


@app.get("/v1/health")
async def health():
    return {"ok": True}


@app.get("/v1/meta")
async def app_meta(request: Request):
    if not rate_ok(client_ip(request)):
        raise HTTPException(429, "too many requests")
    return await run_in_threadpool(meta.info)


@app.get("/v1/privacy")
async def privacy_text(request: Request):
    if not rate_ok(client_ip(request)):
        raise HTTPException(429, "too many requests")
    ver, text = meta.policy()
    if not text:
        raise HTTPException(404, "no policy")
    return {"version": ver, "text": text}


@app.post("/v1/events")
async def events(request: Request):
    ip = client_ip(request)
    if not rate_ok(ip):
        raise HTTPException(429, "too many requests")
    body = await request.body()
    if len(body) > MAX_BODY:
        raise HTTPException(413, "too large")
    try:
        payload = json.loads(body)
    except ValueError:
        raise HTTPException(400, "bad json")
    if not isinstance(payload, dict):
        raise HTTPException(400, "bad json")
    n = await run_in_threadpool(store, payload, country_of(ip))
    await run_in_threadpool(remember_ip, str(payload.get("install_id", "")), ip)
    return {"stored": n}


@app.get("/v1/stats")
async def stats(request: Request, days: int = 30):
    check_admin(request)
    return await run_in_threadpool(summary, max(1, min(days, 365)))


# ---- вход администратора через Telegram ------------------------------------------------------

@app.get("/v1/admin/hint")
async def admin_hint():
    h = await run_in_threadpool(admin_auth.hint)
    if not h:
        raise HTTPException(404, "not configured")
    return h


@app.post("/v1/admin/challenge")
async def admin_challenge(request: Request):
    if not rate_ok(client_ip(request)):
        raise HTTPException(429, "too many requests")
    if len(await request.body()) > 1024:  # тело дочитать: иначе соединение рвётся до ответа (RST)
        raise HTTPException(413, "too large")
    try:
        return await run_in_threadpool(admin_auth.new_challenge)
    except admin_auth.Refused as e:
        raise HTTPException(e.status, e.reason)


@app.post("/v1/admin/token")
async def admin_token(request: Request):
    body = await request.body()
    try:
        data = json.loads(body) if len(body) <= 1024 else None
        cid, code = str(data["id"]), str(data["code"])
    except (ValueError, TypeError, KeyError):
        raise HTTPException(400, "bad json")
    if not admin_auth.redeem(cid, code):
        raise HTTPException(403, "wrong or expired code")
    return await run_in_threadpool(issue_session)


# ---- отчёты о проблемах ------------------------------------------------------------------------

@app.post("/v1/report")
async def report(request: Request):
    ip = client_ip(request)
    if not rate_ok(ip):
        raise HTTPException(429, "too many requests")
    body = await request.body()
    if len(body) > 900 * 1024:
        raise HTTPException(413, "too large")
    try:
        payload = json.loads(body)
        if not isinstance(payload, dict):
            raise ValueError
    except ValueError:
        raise HTTPException(400, "bad json")
    try:
        r = reports.validate(payload)
    except reports.Bad as e:
        raise HTTPException(e.status, e.reason)
    d = db()
    rid = await run_in_threadpool(reports.store, d, r, country_of(ip), ip)
    sent = await run_in_threadpool(reports.deliver, d, rid)
    return {"id": rid, "delivered": sent}


# ---- удаление данных по запросу пользователя -----------------------------------------------------

@app.post("/v1/forget")
async def forget_install(request: Request):
    if not rate_ok(client_ip(request)):
        raise HTTPException(429, "too many requests")
    body = await request.body()
    try:
        iid = str(json.loads(body).get("install_id", "")) if len(body) <= 1024 else ""
    except (ValueError, AttributeError):
        raise HTTPException(400, "bad json")
    if not RE_ID.match(iid):
        raise HTTPException(400, "bad install_id")
    return {"deleted": await run_in_threadpool(forget, iid)}
