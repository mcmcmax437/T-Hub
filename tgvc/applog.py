"""Журнал приложения (~/.tgvc/tgvc-gui.log) — для отчётов о проблемах.

Пишется: время запуска и версия, необработанные исключения (в том числе в фоновых потоках),
ошибки операций с Telegram. Размер ограничен: при запуске файл больше MAX_BYTES переносится
в tgvc-gui.log.1 (хранится один старый).
В отчёт журнал уходит только по желанию пользователя и после очистки: домашняя папка и имя
пользователя Windows заменяются на «~» и «<user>».
"""

import os
import platform
import sys
import threading
import time
import traceback
from pathlib import Path

from . import __version__, config

MAX_BYTES = 1024 * 1024
_lock = threading.Lock()


def path() -> Path:
    return config.home() / "tgvc-gui.log"


def _rotate() -> None:
    p = path()
    try:
        if p.exists() and p.stat().st_size > MAX_BYTES:
            old = p.with_name(p.name + ".1")
            if old.exists():
                old.unlink()
            p.rename(old)
    except OSError:
        pass  # файл занят другим экземпляром приложения — не страшно


def write(text: str) -> None:
    """Добавить запись с меткой времени. Никогда не падает."""
    try:
        line = time.strftime("%Y-%m-%d %H:%M:%S ") + text.rstrip() + "\n"
        with _lock, open(path(), "a", encoding="utf-8") as f:
            f.write(line)
    except Exception:  # noqa: BLE001
        pass


def exception(e: BaseException, where: str = "") -> None:
    tb = "".join(traceback.format_exception(type(e), e, e.__traceback__))
    write(f"ERROR {where}: {type(e).__name__}: {e}\n{tb}")


def setup() -> None:
    """Вызвать один раз при запуске окна."""
    _rotate()
    write(f"=== T-Hub {__version__} · {platform.system()} {platform.release()} · Python {platform.python_version()}")
    prev = sys.excepthook

    def hook(t, e, tb):
        write("CRASH: " + "".join(traceback.format_exception(t, e, tb)))
        if prev is not None and prev is not sys.__excepthook__:
            prev(t, e, tb)
    sys.excepthook = hook

    def thread_hook(args):
        if args.exc_type is SystemExit:
            return
        name = args.thread.name if args.thread else "?"
        write(f"THREAD {name}: " + "".join(traceback.format_exception(args.exc_type, args.exc_value,
                                                                      args.exc_traceback)))
    threading.excepthook = thread_hook


# ---- для отчёта ----------------------------------------------------------------------------------

def scrub(text: str) -> str:
    """Убрать домашнюю папку и имя пользователя (в путях бывает имя человека)."""
    home = str(Path.home())
    user = os.environ.get("USERNAME") or os.environ.get("USER") or ""
    for variant in {home, home.replace("\\", "/"), home.replace("\\", "\\\\")}:
        if variant:
            text = text.replace(variant, "~")
    if user and len(user) >= 3:
        text = text.replace(user, "<user>")
    return text


def tail(max_bytes: int = 256 * 1024) -> str:
    """Последние max_bytes журнала (с предыдущим файлом, если текущий короткий), уже очищенные."""
    chunks = []
    left = max_bytes
    for p in (path(), path().with_name(path().name + ".1")):
        if left <= 0 or not p.exists():
            continue
        try:
            with _lock, open(p, "rb") as f:
                f.seek(0, os.SEEK_END)
                size = f.tell()
                f.seek(max(0, size - left))
                data = f.read()
        except OSError:
            continue
        chunks.insert(0, data.decode("utf-8", "replace"))
        left -= len(data)
    return scrub("".join(chunks))
