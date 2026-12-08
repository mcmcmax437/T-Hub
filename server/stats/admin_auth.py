"""Доступ к статистике по Telegram-аккаунту администратора — без паролей и ключей.

Как это работает:
  1. Приложение скачивает «подсказку» (GET /v1/admin/hint): соль и scrypt-хеш пары «ID:тег»
     администратора и сравнивает её со своим аккаунтом у себя на компьютере — ID и теги обычных
     пользователей никуда не отправляются.
  2. Совпало — приложение просит вход (POST /v1/admin/challenge). Сервер через бота отправляет
     одноразовый код в личный чат аккаунта ADMIN_TG_ID (и сверяет его тег через getChat).
  3. Приложение, вошедшее именно в этот аккаунт, читает код в чате с ботом, удаляет сообщение и
     обменивает код на токен сессии (POST /v1/admin/token).
Прочитать код можно, только находясь в аккаунте администратора, — это и есть доказательство.

Бот используется только для ОТПРАВКИ (sendMessage, getChat, getMe): сервер не читает обновления
бота, поэтому подходит любой уже существующий бот, даже работающий в другой программе. Условие:
с аккаунта администратора боту хотя бы раз написали /start (иначе бот не может писать первым).

Окружение: TG_BOT_TOKEN, ADMIN_TG_ID, ADMIN_TG_USERNAME, ADMIN_HINT_SALT (случайная строка),
ADMIN_SESSION_DAYS (30).
"""

import hashlib
import hmac
import json
import os
import secrets
import threading
import time
import urllib.parse
import urllib.request

CHALLENGE_TTL = 300         # с — сколько живёт код
MAX_ATTEMPTS = 5            # неверных вводов на один код
CHALLENGES_PER_10_MIN = 5   # всего (кто угодно может нажать «войти» — не заваливать чат админа)

_lock = threading.Lock()
_challenges: dict[str, dict] = {}   # id → {"t", "code", "tries"}
_recent: list[float] = []
_cache: dict[str, tuple[float, object]] = {}


class Refused(Exception):
    def __init__(self, status: int, reason: str):
        super().__init__(reason)
        self.status, self.reason = status, reason


def norm_username(u) -> str:
    return str(u or "").strip().lstrip("@").lower()


def admin_id() -> int | None:
    v = os.environ.get("ADMIN_TG_ID", "").strip()
    return int(v) if v.isdigit() else None


def admin_username() -> str:
    return norm_username(os.environ.get("ADMIN_TG_USERNAME"))


def identity(tg_id, username) -> str:
    return f"{int(tg_id)}:{norm_username(username)}"


def bot_token() -> str:
    return os.environ.get("TG_BOT_TOKEN", "").strip()


def configured() -> bool:
    return bool(admin_id() and admin_username() and bot_token() and os.environ.get("ADMIN_HINT_SALT"))


def id_hash(ident: str, salt: str) -> str:
    """Медленный хеш (scrypt) строки «ID:тег»: по подсказке их нельзя быстро подобрать перебором."""
    return hashlib.scrypt(ident.encode(), salt=salt.encode(), n=2 ** 14, r=8, p=1, dklen=32).hex()


def hint() -> dict | None:
    if not configured():
        return None
    salt = os.environ["ADMIN_HINT_SALT"]
    ident = identity(admin_id(), admin_username())
    key = f"hint:{ident}:{salt}"
    if key not in _cache:
        _cache[key] = (0, {"salt": salt, "hash": id_hash(ident, salt), "n": 2 ** 14, "r": 8, "p": 1, "v": 2})
    return _cache[key][1]


# ---- Bot API (только отправка) ---------------------------------------------------------------

def _api(method: str, _http_timeout: float = 10, **params):
    tok = bot_token()
    if not tok:
        return None
    data = urllib.parse.urlencode(params).encode()
    try:
        with urllib.request.urlopen(f"https://api.telegram.org/bot{tok}/{method}", data=data,
                                    timeout=_http_timeout) as r:
            res = json.loads(r.read())
        return res.get("result") if res.get("ok") else None
    except Exception:  # noqa: BLE001 — Telegram недоступен или отказал (например, админ не нажал /start)
        return None


def _cached(key: str, ttl: float, fn):
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < ttl:
        return hit[1]
    val = fn()
    if val is not None:
        _cache[key] = (time.time(), val)
    return val


def bot_username() -> str | None:
    me = _cached(f"me:{bot_token()[:12]}", 3600, lambda: _api("getMe"))
    return (me or {}).get("username")


def admin_tag_ok() -> bool:
    """Тег аккаунта ADMIN_TG_ID сейчас (по данным Telegram) совпадает с ADMIN_TG_USERNAME?"""
    chat = _cached(f"chat:{admin_id()}", 600, lambda: _api("getChat", chat_id=admin_id()))
    return bool(chat) and norm_username(chat.get("username")) == admin_username()


# ---- вход ------------------------------------------------------------------------------------

def _gc(now: float) -> None:
    for cid in [c for c, v in _challenges.items() if now - v["t"] > CHALLENGE_TTL]:
        del _challenges[cid]
    _recent[:] = [t for t in _recent if now - t < 600]


def new_challenge() -> dict:
    """Отправить код в чат администратора. Возвращает {"id", "bot", "ttl"}; иначе Refused."""
    if not configured():
        raise Refused(404, "not configured")
    now = time.time()
    with _lock:
        _gc(now)
        if len(_recent) >= CHALLENGES_PER_10_MIN:
            raise Refused(429, "too many login attempts")
        _recent.append(now)
    bot = bot_username()
    if not bot:
        raise Refused(503, "bot unavailable")
    if not admin_tag_ok():
        raise Refused(403, "admin account check failed")
    cid, code = secrets.token_hex(10), secrets.token_hex(4)
    text = (f"T-Hub · код входа в статистику: thub-{code}\n"
            "Никому его не пересылайте. Приложение T-Hub само удалит это сообщение.")
    if not _api("sendMessage", chat_id=admin_id(), text=text):
        raise Refused(503, "bot cannot message the admin account (send /start to the bot first)")
    with _lock:
        _challenges[cid] = {"t": now, "code": code, "tries": 0}
    return {"id": cid, "bot": bot, "ttl": CHALLENGE_TTL}


def redeem(cid: str, code: str) -> bool:
    """Код верный — True (одноразово). Неверный — False; после MAX_ATTEMPTS код сгорает."""
    with _lock:
        _gc(time.time())
        c = _challenges.get(str(cid))
        if not c:
            return False
        if hmac.compare_digest(c["code"], str(code).strip().lower()):
            del _challenges[cid]
            return True
        c["tries"] += 1
        if c["tries"] >= MAX_ATTEMPTS:
            del _challenges[cid]
        return False


# ---- сессии ----------------------------------------------------------------------------------

def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def session_days() -> int:
    return int(os.environ.get("ADMIN_SESSION_DAYS", "30"))
