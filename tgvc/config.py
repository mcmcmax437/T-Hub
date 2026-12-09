"""Глобальные настройки пользователя (~/.tgvc): API-ключи Telegram, сессия, ключ шифрования."""

import json
import os
import threading
import time
from pathlib import Path


def home() -> Path:
    p = Path(os.environ.get("TGVC_HOME") or (Path.home() / ".tgvc"))
    p.mkdir(parents=True, exist_ok=True)
    return p


# Чтение и запись JSON из разных потоков (интерфейс, отправка, статистика) — по очереди: в Windows
# замена файла, открытого другим потоком на чтение, падает с PermissionError.
_io_lock = threading.RLock()


def read_json(path: Path, default=None):
    with _io_lock:
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            return default


def write_json(path: Path, data) -> None:
    """Атомарная запись JSON: сначала во временный файл, потом замена."""
    with _io_lock:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        for attempt in range(20):  # файл держит другая программа (антивирус, индексатор) — подождать
            try:
                os.replace(tmp, path)
                return
            except PermissionError:
                if attempt == 19:
                    try:
                        os.remove(tmp)
                    except OSError:
                        pass
                    raise
                time.sleep(0.05)


def load_config() -> dict:
    return read_json(home() / "config.json", {}) or {}


def save_config(cfg: dict) -> None:
    write_json(home() / "config.json", cfg)


def update_config(changes: dict | None = None, remove: tuple = ()) -> dict:
    """Прочитать–изменить–записать одним шагом (без потери чужих изменений из других потоков)."""
    with _io_lock:
        cfg = load_config()
        cfg.update(changes or {})
        for k in remove:
            cfg.pop(k, None)
        save_config(cfg)
        return cfg


def known_projects() -> list[str]:
    """Локальные папки проектов, открытые в приложении."""
    return [p for p in load_config().get("projects", []) if (Path(p) / ".tgvc" / "config.json").is_file()]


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
