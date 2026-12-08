"""Отправка отчёта о проблеме разработчику (POST /v1/report). Работает и при выключенной статистике:
отчёт пользователь отправляет сам, видя, что именно уходит."""

import base64
import gzip
import json
import platform
import urllib.error
import urllib.request

from . import __version__, applog, config, telemetry


class ReportError(Exception):
    pass


def system_info() -> str:
    """То, что прикладывается всегда, — показывается пользователю перед отправкой."""
    cfg = config.load_config()
    try:
        from . import _core
        core = f"Rust {_core.threads()} threads"
    except Exception:  # noqa: BLE001
        core = "no Rust core"
    return (f"T-Hub {__version__} · {platform.system()} {platform.release()} ({platform.machine()}) · "
            f"{core} · {cfg.get('language', 'system')} · {cfg.get('theme', 'system')}")


def build(text: str, contact: str = "", context: str = "", with_log: bool = True) -> dict:
    cfg = config.load_config()
    p = {"install_id": telemetry.install_id(), "app_version": __version__,
         "os": f"{platform.system()} {platform.release()}"[:40], "lang": str(cfg.get("language", "system"))[:8],
         "text": (text.strip() + "\n\n" + system_info())[:4000], "contact": contact.strip()[:100],
         "context": applog.scrub(context.strip())[:2000]}
    if with_log:
        log = applog.tail().encode("utf-8")
        if log:
            p["log"] = base64.b64encode(gzip.compress(log)).decode()
    return p


def send(payload: dict, timeout: float = 30.0) -> int:
    """Отправить; возвращает номер отчёта."""
    from .i18n import tr
    req = urllib.request.Request(telemetry.endpoint() + "/report", data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json", "User-Agent": f"T-Hub/{__version__}"},
                                 method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return int(json.loads(r.read()).get("id", 0))
    except urllib.error.HTTPError as e:
        if e.code == 429:
            raise ReportError(tr("Слишком много отчётов подряд. Попробуйте через час.")) from None
        raise ReportError(tr("Сервер не принял отчёт (ошибка {code}).", code=e.code)) from None
    except Exception:  # noqa: BLE001
        raise ReportError(tr("Нет связи с сервером. Проверьте интернет и попробуйте ещё раз.")) from None
