"""Тест сервиса статистики на SQLite (без MySQL и сети).

Запуск:  python server/stats/tests/test_api.py
"""

import hashlib
import os
import sys
import tempfile
import time
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="thub-stats-"))
os.environ["DB_URL"] = "sqlite:///" + str(TMP / "stats.db")
os.environ["ADMIN_KEY_SHA256"] = hashlib.sha256(b"secret-admin-key").hexdigest()
os.environ["THUB_STATS_ENV"] = str(TMP / "none.env")
os.environ["TG_BOT_TOKEN"] = "test-token"
os.environ["ADMIN_TG_ID"] = "123456789"
os.environ["ADMIN_TG_USERNAME"] = "@Max_Admin"
os.environ["ADMIN_HINT_SALT"] = "test-salt"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402

import app as stats_app  # noqa: E402
from db import DB  # noqa: E402
from migrate import migrate  # noqa: E402

ADMIN = {"Authorization": "Bearer secret-admin-key"}


def payload(iid, events, **kw):
    return {"install_id": iid, "app_version": kw.get("ver", "0.2.0"), "os": "Windows 11", "lang": kw.get("lang", "uk"),
            "theme": "dark", "events": events}


def admin_login(c):
    """Вход администратора: подсказка → бот присылает код в чат админа → код меняется на токен."""
    import admin_auth
    sent, chat = [], {"username": "Max_Admin"}

    def fake_api(method, *a, **kw):
        if method == "getMe":
            return {"username": "thub_stats_bot"}
        if method == "getChat":
            return dict(chat) if kw.get("chat_id") == 123456789 else None
        if method == "sendMessage":
            sent.append(kw)
            return {"message_id": len(sent)}
        return None
    admin_auth._api = fake_api
    h = c.get("/v1/admin/hint").json()
    assert h["salt"] == "test-salt" and "123456789" not in str(h) and "max_admin" not in str(h).lower()
    assert admin_auth.id_hash("123456789:max_admin", h["salt"]) == h["hash"]
    assert admin_auth.id_hash("123456789:someone", h["salt"]) != h["hash"]   # тот же ID, другой тег
    assert admin_auth.id_hash("987654321:max_admin", h["salt"]) != h["hash"]  # тот же тег, другой ID
    stats_app._hits.clear()
    r = c.post("/v1/admin/challenge"); assert r.status_code == 200, r.text
    ch = r.json()
    assert ch["bot"] == "thub_stats_bot" and "code" not in ch          # код только в Telegram
    assert len(sent) == 1 and sent[0]["chat_id"] == 123456789          # пришёл именно админу
    code = __import__("re").search(r"thub-([0-9a-f]{8})", sent[0]["text"]).group(1)
    assert c.post("/v1/admin/token", json={"id": ch["id"], "code": "00000000"}).status_code == 403
    r = c.post("/v1/admin/token", json={"id": ch["id"], "code": code})
    assert r.status_code == 200, r.text
    tok = r.json()["token"]
    assert c.post("/v1/admin/token", json={"id": ch["id"], "code": code}).status_code == 403   # одноразовый
    assert c.get("/v1/stats", headers={"Authorization": f"Bearer {tok}"}).status_code == 200
    assert c.get("/v1/stats", headers={"Authorization": f"Bearer {tok}x"}).status_code == 401
    # перебор: 5 неверных — код сгорает
    ch2 = c.post("/v1/admin/challenge").json()
    code2 = __import__("re").search(r"thub-([0-9a-f]{8})", sent[-1]["text"]).group(1)
    for _ in range(5):
        assert c.post("/v1/admin/token", json={"id": ch2["id"], "code": "ffffffff"}).status_code == 403
    assert c.post("/v1/admin/token", json={"id": ch2["id"], "code": code2}).status_code == 403
    # тег аккаунта в Telegram сменился — вход закрыт
    chat["username"] = "renamed"; admin_auth._cache.clear()
    assert c.post("/v1/admin/challenge").status_code == 403
    chat["username"] = "Max_Admin"; admin_auth._cache.clear()
    # не больше 5 запросов кода за 10 минут (не заваливать чат администратора)
    codes = [c.post("/v1/admin/challenge").status_code for _ in range(5)]
    assert 429 in codes, codes
    assert c.post("/v1/admin/token", json={"id": "nope", "code": "x"}).status_code == 403
    assert c.post("/v1/admin/token", content=b"not json").status_code == 400


def main():
    db = DB(os.environ["DB_URL"])
    assert migrate(db, log=lambda *_: None) == ["001_init.sql", "002_admin_sessions.sql"]
    assert migrate(db, log=lambda *_: None) == []  # повторно — ничего
    stats_app.country_of = lambda ip: "UA"
    c = TestClient(stats_app.app)
    assert c.get("/v1/health").json() == {"ok": True}

    a, b = "a" * 32, "b" * 32
    now = time.time()
    r = c.post("/v1/events", json=payload(a, [
        {"name": "app_start", "ts": now - 3600, "props": {"encrypted": True, "pro": False, "projects": "1-5"}},
        {"name": "session_end", "ts": now - 1800, "num": 1800},
        {"name": "push", "props": {"size": "10-100MB", "files": "100-1000", "mode": "enc", "path": "x" * 500}},
        {"name": "commit", "props": {"files": "10-100"}},
        {"name": "error", "props": {"type": "FloodWaitError", "where": "push"}},
        {"name": "BAD NAME"},
    ]))
    assert r.status_code == 200 and r.json() == {"stored": 5}, r.text
    r = c.post("/v1/events", json=payload(b, [
        {"name": "app_start"}, {"name": "session_end", "num": 600}, {"name": "autosync_on"}], ver="0.3.0", lang="pl"))
    assert r.json() == {"stored": 3}

    # защита: плохой ID, пустой список, слишком большой запрос, неверный ключ
    assert c.post("/v1/events", json=payload("zz", [{"name": "x"}])).status_code == 400
    assert c.post("/v1/events", json=payload(a, [])).status_code == 400
    assert c.post("/v1/events", content=b"{" + b" " * (70 * 1024) + b"}").status_code == 413
    assert c.get("/v1/stats").status_code == 401
    assert c.get("/v1/stats", headers={"Authorization": "Bearer wrong"}).status_code == 401

    s = c.get("/v1/stats?days=30", headers=ADMIN).json()
    assert s["installs_total"] == 2 and s["active_1d"] == 2, s
    assert s["launches"] == 2
    assert s["avg_session_min"] == 20.0, s["avg_session_min"]  # (1800 + 600) / 2 с
    assert s["countries"] == [["UA", 2]]
    feats = {f[0]: f[1] for f in s["features"]}
    assert feats == {"push": 1, "commit": 1, "autosync_on": 1}, feats
    assert s["errors"] == [["FloodWaitError · push", 1]]
    assert dict(s["breakdown"]["push"]["size"]) == {"10-100MB": 1}
    assert dict(s["breakdown"]["app_start"]["encrypted"]) == {"True": 1}
    assert sorted(v for v, _ in s["app_version"]) == ["0.2.0", "0.3.0"]
    assert len(s["daily"]) >= 1 and s["daily"][-1][1] >= 1

    # путь из props обрезан до 48 символов
    with db.conn() as cn:
        with cn.cursor() as cur:
            cur.execute("SELECT props FROM events WHERE name = 'push'")
            assert len(cur.fetchone()[0]) < 120

    # ограничение частоты
    stats_app._hits.clear()
    codes = [c.post("/v1/events", json=payload(a, [{"name": "app_start"}])).status_code for _ in range(35)]
    assert codes.count(429) == 5, codes
    admin_login(c)
    print("СЕРВИС СТАТИСТИКИ: ВСЕ ТЕСТЫ ПРОЙДЕНЫ")


if __name__ == "__main__":
    main()
