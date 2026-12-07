"""Реклама и T-Hub Pro (без рекламы) — без собственного сервера.

Баннеры
  Лёгкие текстовые баннеры без трекинга. Список берётся из JSON по адресу ADS_FEED_URL
  (например, файл в GitHub Pages, который вы правите сами) и кешируется на 6 часов.
  Пока адрес не задан или нет сети — показываются встроенные баннеры T-Hub.
  Формат ленты:
    {"rotate_seconds": 45,
     "banners": [{"id": "x", "title": "…", "text": "…", "url": "https://…",
                  "icon": "star", "langs": ["en", "uk"], "weight": 1}]}

Pro
  Покупка — на странице магазина (подписка или разовый платёж), ключ приходит на почту.
  Ключ проверяется через публичный License API Lemon Squeezy (секретный ключ не нужен):
  активация привязывает ключ к этому компьютеру, проверка повторяется раз в 3 дня,
  без сети Pro работает ещё 14 дней. Подписка закончилась → ключ «expired» → реклама вернётся.
"""

import json
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request

from . import config

# ---- настройки магазина (заполните после создания магазина, см. ROADMAP.md) ----------------
STORE = {
    "ads_feed_url": None,          # "https://<user>.github.io/t-hub-ads/feed.json"
    "checkout_monthly": None,      # ссылка на оплату подписки (Lemon Squeezy checkout)
    "checkout_lifetime": None,     # ссылка на разовую покупку
    "price_monthly": "",           # подпись на кнопке, например "$1.99 / мес"
    "price_lifetime": "",          # например "$14.99"
    "store_id": None,              # id магазина Lemon Squeezy — ключи чужих магазинов не принимаются
    "product_ids": [],             # id товаров T-Hub Pro (пусто — любой товар магазина)
}

LS_API = "https://api.lemonsqueezy.com/v1/licenses/"
REVALIDATE = 3 * 24 * 3600
OFFLINE_GRACE = 14 * 24 * 3600
FEED_TTL = 6 * 3600
TIMEOUT = 8

# встроенные баннеры: собственные предложения T-Hub (переводятся в интерфейсе)
HOUSE_BANNERS = [
    {"id": "pro", "title": "T-Hub Pro", "text": "Без рекламы — подписка или разовая покупка",
     "url": "action:pro", "icon": "star"},
    {"id": "star", "title": "Нравится T-Hub?", "text": "Поставьте звезду на GitHub — это очень помогает",
     "url": "https://github.com/mcmcmax437/T-Hub", "icon": "github"},
    {"id": "issue", "title": "Идея или ошибка?", "text": "Расскажите нам на GitHub",
     "url": "https://github.com/mcmcmax437/T-Hub/issues/new", "icon": "warn"},
]


class LicenseError(Exception):
    pass


# ---- лицензия ----------------------------------------------------------------------------------

def _license_path():
    return config.home() / "license.json"


def load_license() -> dict | None:
    return config.read_json(_license_path())


def _save_license(data: dict | None) -> None:
    if data is None:
        try:
            _license_path().unlink()
        except OSError:
            pass
    else:
        config.write_json(_license_path(), data)


def is_pro(lic: dict | None = None) -> bool:
    lic = lic if lic is not None else load_license()
    if not lic or lic.get("status") != "active":
        return False
    exp = lic.get("expires_at")
    if exp and exp < time.time():
        return False
    return time.time() - lic.get("checked_at", 0) < OFFLINE_GRACE


def needs_revalidation(lic: dict | None = None) -> bool:
    lic = lic if lic is not None else load_license()
    return bool(lic) and time.time() - lic.get("checked_at", 0) > REVALIDATE


def _post(action: str, fields: dict) -> dict:
    req = urllib.request.Request(LS_API + action, data=urllib.parse.urlencode(fields).encode(),
                                 headers={"Accept": "application/json", "User-Agent": "T-Hub"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:  # 4xx приходят с JSON и полем error
        try:
            return json.loads(e.read())
        except Exception:  # noqa: BLE001
            raise LicenseError(f"Сервер лицензий ответил ошибкой {e.code}.") from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise LicenseError("Нет связи с сервером лицензий. Проверьте интернет.") from None


def _iso_to_ts(value) -> float | None:
    if not value:
        return None
    from datetime import datetime
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _check_store(meta: dict) -> None:
    if STORE["store_id"] and str(meta.get("store_id")) != str(STORE["store_id"]):
        raise LicenseError("Этот ключ не от T-Hub.")
    if STORE["product_ids"] and str(meta.get("product_id")) not in {str(x) for x in STORE["product_ids"]}:
        raise LicenseError("Этот ключ не от T-Hub Pro.")


def _record(key: str, instance_id: str, res: dict) -> dict:
    lk = res.get("license_key") or {}
    meta = res.get("meta") or {}
    data = {"key": key, "instance_id": instance_id, "status": lk.get("status", "inactive"),
            "expires_at": _iso_to_ts(lk.get("expires_at")), "checked_at": time.time(),
            "product": meta.get("product_name", ""), "variant": meta.get("variant_name", "")}
    _save_license(data)
    return data


def activate(key: str) -> dict:
    """Активирует ключ на этом компьютере. Имя устройства — случайное, без личных данных."""
    key = key.strip()
    if not key:
        raise LicenseError("Введите ключ.")
    res = _post("activate", {"license_key": key, "instance_name": f"T-Hub {secrets.token_hex(4)}"})
    if not res.get("activated"):
        raise LicenseError(res.get("error") or "Ключ не подошёл.")
    _check_store(res.get("meta") or {})
    data = _record(key, (res.get("instance") or {}).get("id", ""), res)
    if not is_pro(data):
        raise LicenseError("Срок действия ключа истёк.")
    return data


def revalidate() -> dict | None:
    """Повторная проверка. Без сети ничего не меняет (действует запас OFFLINE_GRACE)."""
    lic = load_license()
    if not lic:
        return None
    res = _post("validate", {"license_key": lic["key"], "instance_id": lic.get("instance_id", "")})
    if res.get("valid") is False and not res.get("license_key"):
        lic["status"] = "inactive"
        lic["checked_at"] = time.time()
        _save_license(lic)
        return lic
    _check_store(res.get("meta") or {})
    return _record(lic["key"], lic.get("instance_id", ""), res)


def deactivate() -> None:
    """Отвязать ключ от этого компьютера (чтобы перенести на другой)."""
    lic = load_license()
    if lic:
        try:
            _post("deactivate", {"license_key": lic["key"], "instance_id": lic.get("instance_id", "")})
        finally:
            _save_license(None)


# ---- лента баннеров ------------------------------------------------------------------------------

def _feed_cache():
    return config.cache_dir() / "ads.json"


def _valid_banner(b) -> bool:
    return (isinstance(b, dict) and isinstance(b.get("title"), str) and isinstance(b.get("url"), str)
            and b["url"].startswith("https://"))


def load_feed(lang: str, refresh: bool = True) -> tuple[list[dict], int]:
    """Баннеры для языка lang и интервал смены (с). Ошибки сети — встроенные баннеры."""
    rotate = 45
    data = None
    cached = config.read_json(_feed_cache())
    url = STORE["ads_feed_url"]
    if url and cached and cached.get("url") == url and time.time() - cached.get("fetched", 0) < FEED_TTL:
        data = cached.get("data")
    elif url and refresh:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "T-Hub"})
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                data = json.loads(r.read(512 * 1024))
            config.write_json(_feed_cache(), {"url": url, "fetched": time.time(), "data": data})
        except Exception:  # noqa: BLE001 — нет сети или лента повреждена
            data = (cached or {}).get("data") if cached and cached.get("url") == url else None
    banners: list[dict] = []
    if isinstance(data, dict):
        rotate = int(data.get("rotate_seconds") or rotate)
        for b in data.get("banners") or []:
            if _valid_banner(b) and (not b.get("langs") or lang in b["langs"]):
                banners += [b] * max(1, min(10, int(b.get("weight") or 1)))
    return banners, max(15, rotate)
