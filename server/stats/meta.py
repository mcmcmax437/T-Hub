"""Что приложение проверяет при запуске: редакция политики конфиденциальности и последняя версия T-Hub.

Политика — файл PRIVACY.md, который деплой кладёт рядом с app.py (из корня репозитория). Номер редакции
берётся из строки «**Редакція / Version:** 1.1». Чтобы все пользователи заново приняли политику, достаточно
изменить PRIVACY.md, поднять номер редакции и отправить в main — GitHub Actions задеплоит файл.

Последняя версия приложения — последний релиз на GitHub (кешируется на час; без связи с GitHub — последнее
известное значение). Для обновления из приложения отдаются ссылка на zip, его размер и SHA-256 (поле digest,
которое GitHub считает сам, или строка «SHA-256 … `хеш`» в описании релиза) — приложение ставит обновление,
только если хеш скачанного файла совпал.
"""

import json
import os
import re
import threading
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = os.environ.get("GITHUB_REPO", "mcmcmax437/T-Hub")
RE_VERSION = re.compile(r"\*\*Редакція / Version:\*\*\s*([0-9]+(?:\.[0-9]+)*)")
RE_SHA_NOTE = re.compile(r"SHA-256[^`\n]*`([0-9A-Fa-f]{64})`")
RELEASE_TTL = 3600

_lock = threading.Lock()
_release: dict = {"at": 0.0, "value": None}


def policy_path() -> Path | None:
    for p in (os.environ.get("PRIVACY_FILE"), HERE / "PRIVACY.md", HERE.parent.parent / "PRIVACY.md"):
        if p and Path(p).is_file():
            return Path(p)
    return None


def policy() -> tuple[str | None, str]:
    """(редакция, текст) — текст читается каждый раз, файл маленький."""
    p = policy_path()
    if not p:
        return None, ""
    text = p.read_text("utf-8")
    m = RE_VERSION.search(text)
    return (m.group(1) if m else None), text


def _fetch_release() -> dict | None:
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/releases/latest",
                                 headers={"Accept": "application/vnd.github+json", "User-Agent": "T-Hub-stats"})
    with urllib.request.urlopen(req, timeout=8) as r:
        data = json.loads(r.read())
    if data.get("draft") or data.get("prerelease"):
        return None
    asset = next((a for a in data.get("assets") or [] if str(a.get("name", "")).lower().endswith(".zip")), None) or {}
    sha = str(asset.get("digest") or "")
    sha = sha.split(":", 1)[1] if sha.lower().startswith("sha256:") else ""
    if not sha:
        m = RE_SHA_NOTE.search(str(data.get("body") or ""))
        sha = m.group(1) if m else ""
    return {"version": str(data.get("tag_name", "")).lstrip("vV") or None,
            "page": data.get("html_url") or f"https://github.com/{REPO}/releases/latest",
            "download": asset.get("browser_download_url"), "sha256": sha.lower() or None,
            "size": asset.get("size"), "notes": str(data.get("body") or "")[:8000]}


def latest_release() -> dict | None:
    with _lock:
        if time.time() - _release["at"] < RELEASE_TTL:
            return _release["value"]
        _release["at"] = time.time()   # и при ошибке — не дёргать GitHub на каждый запрос
    try:
        value = _fetch_release()
    except Exception:  # noqa: BLE001 — GitHub недоступен: оставить прошлое значение
        return _release["value"]
    with _lock:
        _release["value"] = value
    return value


def info() -> dict:
    ver, _ = policy()
    rel = latest_release() or {}
    return {"policy_version": ver, "latest_version": rel.get("version"),
            "release_page": rel.get("page") or f"https://github.com/{REPO}/releases/latest",
            "download_url": rel.get("download"), "download_sha256": rel.get("sha256"),
            "download_size": rel.get("size"), "release_notes": rel.get("notes")}
