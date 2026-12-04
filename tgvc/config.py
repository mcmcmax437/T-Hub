"""Глобальные настройки пользователя (~/.tgvc): API-ключи Telegram, сессия, ключ шифрования."""

import json
import os
from pathlib import Path


def home() -> Path:
    p = Path(os.environ.get("TGVC_HOME") or (Path.home() / ".tgvc"))
    p.mkdir(parents=True, exist_ok=True)
    return p


def read_json(path: Path, default=None):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def write_json(path: Path, data) -> None:
    """Атомарная запись JSON: сначала во временный файл, потом замена."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def load_config() -> dict:
    return read_json(home() / "config.json", {}) or {}


def save_config(cfg: dict) -> None:
    write_json(home() / "config.json", cfg)


def known_projects() -> list[str]:
    """Локальные папки проектов, открытые в приложении."""
    return [p for p in load_config().get("projects", []) if (Path(p) / ".tgvc").is_dir()]


def remember_project(path) -> None:
    cfg = load_config()
    p = str(Path(path).resolve())
    lst = [x for x in cfg.get("projects", []) if x != p]
    cfg["projects"] = [p] + lst
    save_config(cfg)


def forget_project(path) -> None:
    cfg = load_config()
    p = str(Path(path).resolve())
    cfg["projects"] = [x for x in cfg.get("projects", []) if x != p]
    save_config(cfg)


def session_path() -> str:
    return str(home() / "telegram")


def key_path() -> Path:
    return home() / "key.json"


def cache_dir() -> Path:
    p = home() / "cache"
    p.mkdir(parents=True, exist_ok=True)
    return p
