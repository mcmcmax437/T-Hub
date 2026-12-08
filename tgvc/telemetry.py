"""Статистика использования T-Hub (можно выключить в Настройках). Подробно — PRIVACY.md.

Что отправляется: случайный ID установки (не связан с аккаунтом Telegram), версии T-Hub и Windows,
язык, тема, названия использованных функций, округлённые объёмы («100–1000 файлов»), тип ошибки
и длительность сессии. Никогда не отправляются: имена файлов, папок и проектов, содержимое,
номер телефона, имя или ID аккаунта. Страну сервер определяет по IP; сам IP хранится 90 дней
только для защиты от злоупотреблений. forget() удаляет с сервера все данные этой установки.

События копятся в очереди (в памяти и в файле) и уходят пачкой раз в минуту в фоновом потоке —
работа приложения от этого не зависит; без сети очередь просто ждёт.
"""

import json
import platform
import re
import threading
import time
import urllib.request
import uuid

from . import __version__, config

ENDPOINT = "https://thub.tereshkovych.com.ua/v1"
FLUSH_EVERY = 60.0
MAX_QUEUE = 500
ALIVE_EVERY = 300.0  # с — как часто отмечать «сессия ещё идёт» (на случай аварийного закрытия)

_lock = threading.Lock()
_flush_lock = threading.Lock()  # фоновая отправка и отправка при выходе не шлют одну пачку дважды
_queue: list[dict] = []
_loaded = False
_thread: threading.Thread | None = None
_stop = threading.Event()
_session_start: float | None = None


def endpoint() -> str:
    return config.load_config().get("telemetry_url", ENDPOINT).rstrip("/")


def enabled() -> bool:
    return bool(config.load_config().get("telemetry", True))


# ---- согласие с политикой конфиденциальности ------------------------------------------------
# Редакция политики — строка «Редакція / Version: 1.1» в PRIVACY.md. Требуемая редакция — самая новая из
# известных: вшитой в приложение и той, что сообщил сервер (GET /v1/meta). Согласие хранится с номером
# редакции; если требуемая новее — выбора нет, и статистика не отправляется, пока пользователь не ответит.

def version_key(v) -> tuple:
    """«1.10» > «1.9», «1.0» == «1»."""
    parts = [int(x) for x in re.findall(r"\d+", str(v or ""))]
    while parts and parts[-1] == 0:
        parts.pop()
    return tuple(parts)


def policy_required() -> str:
    return str(config.load_config().get("policy_required") or "1")


def require_policy(version) -> bool:
    """Запомнить, что нужна как минимум эта редакция. True — требование выросло."""
    if version and version_key(version) > version_key(policy_required()):
        config.update_config({"policy_required": str(version)})
        return True
    return False


def consented() -> bool | None:
    """Выбор по требуемой редакции политики: True — принята, False — отклонена, None — ещё не спрашивали.

    Пока выбора нет, события копятся локально и не отправляются.
    """
    c = config.load_config().get("privacy_consent")
    if isinstance(c, dict) and version_key(c.get("v")) >= version_key(policy_required()):
        return bool(c.get("accepted"))
    return None


def set_consent(accepted: bool, version=None) -> None:
    """Записать выбор по редакции version. Отказ выключает статистику (её можно включить позже в Настройках)."""
    version = str(version or policy_required())
    require_policy(version)
    config.update_config({"privacy_consent": {"v": version, "accepted": bool(accepted)}})
    if not accepted:
        set_enabled(False)


def _get_json(path: str, timeout: float) -> dict:
    req = urllib.request.Request(endpoint() + path, headers={"User-Agent": f"T-Hub/{__version__}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read() or b"{}")
    return data if isinstance(data, dict) else {}


def fetch_meta(timeout: float = 8.0) -> dict:
    """{policy_version, latest_version, release_page, download_url} с сервера. Бросает исключение без сети."""
    return _get_json("/meta", timeout)


def fetch_policy(timeout: float = 10.0) -> tuple[str | None, str]:
    """(редакция, текст PRIVACY.md) с сервера."""
    d = _get_json("/privacy", timeout)
    return d.get("version"), str(d.get("text") or "")


def set_enabled(on: bool) -> None:
    config.update_config({"telemetry": bool(on)})
    if not on:
        with _lock:
            _queue.clear()
            _save_queue()


def install_id() -> str:
    iid = config.load_config().get("install_id")
    if not iid or len(iid) != 32:
        iid = uuid.uuid4().hex
        config.update_config({"install_id": iid})
    return iid


# ---- округление объёмов ---------------------------------------------------------------------

def bucket_count(n: int) -> str:
    for lim, label in ((1, "0"), (10, "1-9"), (100, "10-99"), (1000, "100-999"), (10000, "1k-9.9k")):
        if n < lim:
            return label
    return "10k+"


def bucket_bytes(b: int) -> str:
    mb = b / 1048576
    for lim, label in ((1, "<1MB"), (10, "1-10MB"), (100, "10-100MB"), (1024, "100MB-1GB"), (10240, "1-10GB")):
        if mb < lim:
            return label
    return "10GB+"


# ---- очередь ---------------------------------------------------------------------------------

def _queue_path():
    return config.home() / "telemetry_queue.json"


def _load_queue() -> None:
    global _loaded
    if _loaded:
        return
    _loaded = True
    q = config.read_json(_queue_path(), []) or []
    if isinstance(q, list):
        _queue[:0] = [e for e in q if isinstance(e, dict)][-MAX_QUEUE:]


def _save_queue() -> None:
    try:
        config.write_json(_queue_path(), _queue[-MAX_QUEUE:])
    except OSError:
        pass


def track(name: str, num: int | float | None = None, **props) -> None:
    """Записать событие (без сети — отправится позже). Безопасно вызывать из любого потока."""
    try:
        _track(name, num, props)
    except Exception:  # noqa: BLE001 — статистика никогда не ломает работу приложения
        pass


def _track(name: str, num, props: dict) -> None:
    if not enabled():
        return
    e = {"name": name, "ts": int(time.time())}
    if props:
        e["props"] = {k: (v if isinstance(v, (bool, int)) else str(v)[:48]) for k, v in props.items()}
    if num is not None:
        e["num"] = int(num)
    with _lock:
        _load_queue()
        _queue.append(e)
        del _queue[:-MAX_QUEUE]
        _save_queue()


def error(e: BaseException, where: str) -> None:
    """Тип ошибки и место — без текста (в нём бывают пути и имена)."""
    track("error", type=type(e).__name__, where=where)


def _payload(events: list[dict]) -> dict:
    cfg = config.load_config()
    return {"install_id": install_id(), "app_version": __version__,
            "os": f"{platform.system()} {platform.release()}"[:40],
            "lang": str(cfg.get("language", "system"))[:8], "theme": str(cfg.get("theme", "system"))[:8],
            "events": events}


def flush(timeout: float = 10.0) -> bool:
    """Отправить накопленное. True — очередь пуста."""
    if not enabled():
        return True
    if not _flush_lock.acquire(timeout=timeout):
        return False
    try:
        return _flush(timeout)
    finally:
        _flush_lock.release()


def _flush(timeout: float) -> bool:
    if consented() is None:
        return False  # пользователь ещё не ответил на политику конфиденциальности — ничего не отправляем
    with _lock:
        _load_queue()
        batch = _queue[:200]
    if not batch:
        return True
    req = urllib.request.Request(endpoint() + "/events", data=json.dumps(_payload(batch)).encode(),
                                 headers={"Content-Type": "application/json", "User-Agent": f"T-Hub/{__version__}"},
                                 method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            ok = 200 <= r.status < 300
    except urllib.error.HTTPError as err:
        ok = err.code == 400  # сервер отверг пачку как неверную — не повторять её вечно
    except Exception:  # noqa: BLE001 — нет сети и т. п.: попробуем позже
        return False
    if ok:
        with _lock:
            del _queue[:len(batch)]
            _save_queue()
    return ok


def forget(timeout: float = 15.0) -> dict:
    """Удалить с сервера все данные этой установки и очистить локальную очередь. Бросает исключение при ошибке."""
    with _flush_lock:
        req = urllib.request.Request(endpoint() + "/forget", data=json.dumps({"install_id": install_id()}).encode(),
                                     headers={"Content-Type": "application/json",
                                              "User-Agent": f"T-Hub/{__version__}"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                res = json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as err:
            raise RuntimeError(f"Сервер ответил ошибкой {err.code}") from None
        except OSError as err:
            raise RuntimeError(f"Нет связи с сервером: {getattr(err, 'reason', err)}") from None
        with _lock:
            _queue.clear()
            _save_queue()
    return res


# ---- сессия ----------------------------------------------------------------------------------

def _alive_path():
    return config.home() / "telemetry_session.json"


def start_session(**props) -> None:
    """Запуск приложения: закрыть прошлую сессию, если она оборвалась, и начать новую."""
    global _session_start, _thread
    if not enabled():
        return
    prev = config.read_json(_alive_path(), None)
    if isinstance(prev, dict) and prev.get("start") and prev.get("alive"):
        dur = max(0, int(prev["alive"] - prev["start"]))
        if dur:
            track("session_end", num=dur, crashed=True)
    _session_start = time.time()
    _mark_alive()
    track("app_start", **props)
    if _thread is None:
        _stop.clear()
        _thread = threading.Thread(target=_loop, name="telemetry", daemon=True)
        _thread.start()


def _mark_alive() -> None:
    if _session_start is not None:
        try:
            config.write_json(_alive_path(), {"start": _session_start, "alive": time.time()})
        except OSError:
            pass


def end_session() -> None:
    """Выход из приложения: длительность сессии и последняя быстрая попытка отправки."""
    global _session_start
    if _session_start is None:
        return
    track("session_end", num=int(time.time() - _session_start))
    _session_start = None
    try:
        _alive_path().unlink()
    except OSError:
        pass
    _stop.set()
    flush(timeout=2.0)


def _loop() -> None:
    last_alive = time.monotonic()
    while not _stop.wait(FLUSH_EVERY):
        if time.monotonic() - last_alive >= ALIVE_EVERY:
            _mark_alive()
            last_alive = time.monotonic()
        flush()
