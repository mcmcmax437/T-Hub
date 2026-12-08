"""Настройки сервиса из окружения (на сервере — /usr/src/T-Hub-data-collection/thub-stats.env, в Git его нет)."""

import os
from pathlib import Path

ENV_FILE = Path(os.environ.get("THUB_STATS_ENV", "/usr/src/T-Hub-data-collection/thub-stats.env"))


def load_env() -> None:
    """Читает KEY=VALUE из файла окружения, не перезаписывая уже заданные переменные."""
    if not ENV_FILE.is_file():
        return
    for line in ENV_FILE.read_text("utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"'))
