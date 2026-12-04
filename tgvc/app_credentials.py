"""Идентификатор приложения в Telegram (api_id / api_hash).

Это «паспорт» программы, а не данные пользователя: разработчик получает его
один раз на my.telegram.org и встраивает в сборку. Пользователи входят только
своим аккаунтом (QR-код или номер телефона).

Порядок поиска:
  1. свои ключи пользователя в ~/.tgvc/config.json («Использовать свой api_id»);
  2. переменные окружения TGVC_API_ID / TGVC_API_HASH;
  3. ключи, встроенные при сборке (tgvc/_embedded_api.py — генерируется
     скриптом packaging/embed_credentials.py и не хранится в Git).
"""

import os

from . import config


def get_api() -> tuple[int, str] | None:
    cfg = config.load_config()
    if cfg.get("api_id") and cfg.get("api_hash"):
        return int(cfg["api_id"]), cfg["api_hash"]
    if os.environ.get("TGVC_API_ID") and os.environ.get("TGVC_API_HASH"):
        return int(os.environ["TGVC_API_ID"]), os.environ["TGVC_API_HASH"]
    try:
        from ._embedded_api import API_HASH, API_ID  # type: ignore
        if API_ID and API_HASH:
            return int(API_ID), API_HASH
    except ImportError:
        pass
    return None


def has_embedded() -> bool:
    try:
        from ._embedded_api import API_HASH, API_ID  # type: ignore  # noqa: F401
        return bool(API_ID and API_HASH)
    except ImportError:
        return False
