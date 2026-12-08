"""Доступ к статистике для аккаунта администратора — без паролей и ключей.

Сервер публикует соль и медленный хеш (scrypt) пары «Telegram-ID : тег» администратора — должны
совпасть оба. Приложение сравнивает её со своим вошедшим аккаунтом прямо на компьютере: ID и теги
обычных пользователей никуда не уходят.
Если совпало — сервер через бота присылает одноразовый код в личный чат администратора; приложение
(вошедшее как раз в этот аккаунт) читает код, удаляет сообщение и получает токен сессии (30 дней).
Прочитать код может только тот, кто находится в аккаунте администратора.
"""

import hashlib
import json
import re
import time
import urllib.error
import urllib.request

from . import __version__, config, telemetry

RE_CODE = re.compile(r"thub-([0-9a-f]{8})\b")
_hint: dict | None = None
_hint_at = 0.0


class AdminError(Exception):
    pass


def _request(path: str, data: dict | None = None, token: str | None = None, timeout: float = 10.0):
    headers = {"User-Agent": f"T-Hub/{__version__}"}
    body = None
    if data is not None:
        body = json.dumps(data).encode()
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(telemetry.endpoint() + path, data=body, headers=headers,
                                 method="POST" if data is not None else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, json.loads(r.read() or b"null")


# ---- локальное состояние ------------------------------------------------------------------

def is_admin() -> bool:
    """Есть действующий токен (проверен для текущего аккаунта)."""
    cfg = config.load_config()
    return bool(cfg.get("admin_token")) and cfg.get("admin_token_exp", 0) > time.time()


def identity(tg_id, username) -> str:
    return f"{int(tg_id)}:{str(username or '').strip().lstrip('@').lower()}"


def token_for(tg_id: int, username: str | None) -> str | None:
    """Токен действителен, только если аккаунт тот же: и ID, и тег."""
    cfg = config.load_config()
    if cfg.get("admin_tg_id") == tg_id and cfg.get("admin_tg_user") == identity(tg_id, username) and is_admin():
        return cfg["admin_token"]
    return None


def clear() -> None:
    keys = ("admin_token", "admin_token_exp", "admin_tg_id", "admin_tg_user", "admin_key")
    if any(k in config.load_config() for k in keys):
        config.update_config(remove=keys)


# ---- вход ------------------------------------------------------------------------------------

def hint(max_age: float = 3600) -> dict | None:
    global _hint, _hint_at
    if _hint is not None and time.time() - _hint_at < max_age:
        return _hint or None
    try:
        _, h = _request("/admin/hint", timeout=8)
        _hint = h if isinstance(h, dict) and h.get("salt") and h.get("hash") else {}
    except Exception:  # noqa: BLE001 — 404 (не настроено) или нет сети
        _hint = {}
    _hint_at = time.time()
    return _hint or None


def matches(tg_id: int | None, username: str | None, h: dict | None = None) -> bool:
    """Это аккаунт администратора (совпали и ID, и тег)? Проверка целиком на этом компьютере."""
    h = h if h is not None else hint()
    if not h or not tg_id or not username:
        return False
    try:
        got = hashlib.scrypt(identity(tg_id, username).encode(), salt=str(h["salt"]).encode(), n=int(h.get("n", 2 ** 14)),
                             r=int(h.get("r", 8)), p=int(h.get("p", 1)), dklen=32, maxmem=64 * 1024 * 1024).hex()
    except (ValueError, KeyError, TypeError):
        return False
    return got == h["hash"]


def start_login() -> dict:
    """Попросить сервер прислать код в чат с ботом: {"id", "bot", "ttl"}."""
    _, ch = _request("/admin/challenge", data={})
    if not isinstance(ch, dict) or not ch.get("bot") or not ch.get("id"):
        raise AdminError("bad challenge")
    return ch


def read_code(remote, bot: str, since: float, wait: float = 20.0) -> str | None:
    """Найти код в чате с ботом (только свежие входящие), удалить сообщение. Выполняется в потоке Telegram."""
    end = time.time() + wait
    while time.time() < end:
        for m in remote.bot_messages(bot, 5):
            hit = RE_CODE.search(m.get("text") or "")
            if hit and m.get("ts", 0) >= since - 60:
                try:
                    remote.delete_chat_messages(bot, [m["id"]])
                except Exception:  # noqa: BLE001 — не удалилось — не страшно, код одноразовый
                    pass
                return hit.group(1)
        time.sleep(1.0)
    return None


def finish_login(cid: str, code: str, tg_id: int, username: str | None) -> bool:
    """Обменять код на токен сессии и сохранить его."""
    try:
        status, res = _request("/admin/token", data={"id": cid, "code": code})
    except Exception:  # noqa: BLE001
        return False
    if status == 200 and isinstance(res, dict) and res.get("token"):
        config.update_config({"admin_token": res["token"], "admin_token_exp": int(res.get("expires", 0)),
                              "admin_tg_id": tg_id, "admin_tg_user": identity(tg_id, username)})
        return True
    return False


# ---- данные ----------------------------------------------------------------------------------

def fetch_stats(days: int = 30, timeout: float = 20.0) -> dict:
    from .i18n import tr
    tok = config.load_config().get("admin_token")
    if not tok:
        raise AdminError(tr("Нет доступа к статистике."))
    try:
        _, res = _request(f"/stats?days={int(days)}", token=tok, timeout=timeout)
        return res
    except urllib.error.HTTPError as err:
        if err.code == 401:
            clear()
            raise AdminError(tr("Доступ к статистике истёк — он восстановится при следующем входе.")) from None
        raise AdminError(tr("Сервер статистики ответил ошибкой {code}.", code=err.code)) from None
    except Exception:  # noqa: BLE001
        raise AdminError(tr("Нет связи с сервером статистики.")) from None
