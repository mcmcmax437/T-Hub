import os

from .. import config
from ..errors import NotLoggedIn
from .base import Remote


def is_local_backend() -> bool:
    spec = os.environ.get("TGVC_REMOTE") or config.load_config().get("backend", "telegram")
    return spec.startswith("local:")


def open_remote(interactive_login: bool = False, require_auth: bool = True) -> Remote:
    """Открывает хранилище: Telegram или локальную папку (TGVC_REMOTE=local:<путь>)."""
    spec = os.environ.get("TGVC_REMOTE") or config.load_config().get("backend", "telegram")
    if spec.startswith("local:"):
        from .local import LocalRemote
        return LocalRemote(spec[len("local:"):])

    from ..app_credentials import get_api
    from .telegram import TelegramRemote
    api = get_api()
    if api is None:
        raise NotLoggedIn("Не заданы api_id / api_hash приложения. Выполните: tgvc login")
    return TelegramRemote(api[0], api[1], config.session_path(),
                          interactive_login=interactive_login, require_auth=require_auth)
