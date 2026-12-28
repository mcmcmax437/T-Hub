"""Фоновый поток для всех медленных операций (Telegram, хеширование файлов).

Интерфейс никогда не ждёт сеть: задачи ставятся в очередь одного потока,
результат возвращается в главный поток через сигнал Qt. Один поток владеет
event loop'ом Telethon и единственным подключением к Telegram.
"""

import asyncio
import queue
import threading
from typing import Callable

from PySide6.QtCore import QObject, Signal

from .. import sync
from ..errors import is_session_lost
from ..keys import load_cipher
from ..remote import open_remote


class _Bridge(QObject):
    done = Signal(object, object, object)   # (on_ok, on_err), результат, ошибка
    progress = Signal(str, int, int)        # подпись, текущее, всего
    busy = Signal(bool, str)                # занят?, описание задачи
    logged_out = Signal()                   # Telegram сообщил, что вход больше не действует
    queue = Signal(object)                  # очередь отправки (sync.queue_listener)


class Worker:
    def __init__(self):
        self.bridge = _Bridge()
        self.bridge.done.connect(self._deliver)
        self._q: queue.Queue = queue.Queue()
        self._remote = None
        self._pending = 0
        self._thread = threading.Thread(target=self._run, name="tgvc-worker", daemon=True)
        self._thread.start()
        sync.progress_factory = self._progress_for
        sync.queue_listener = self.bridge.queue.emit

    # ---- вызывается из главного потока --------------------------------------------

    def submit(self, fn: Callable, on_ok: Callable | None = None,
               on_err: Callable | None = None, label: str = "") -> None:
        self._pending += 1
        self.bridge.busy.emit(True, label)
        self._q.put((fn, on_ok, on_err, label))

    @property
    def idle(self) -> bool:
        return self._pending == 0

    def _deliver(self, cbs, result, error):
        on_ok, on_err = cbs
        self._pending -= 1
        if self._pending == 0:
            self.bridge.busy.emit(False, "")
        if error is not None:
            if on_err:
                on_err(error)
        elif on_ok:
            on_ok(result)

    # ---- выполняется в фоновом потоке ------------------------------------------------

    def remote(self):
        """Постоянное подключение к Telegram (создаётся при первом обращении)."""
        if self._remote is None:
            self._remote = open_remote()
        return self._remote

    def remote_and_key(self):
        return self.remote(), load_cipher()

    def reset_remote(self):
        if self._remote is not None:
            try:
                self._remote.close()
            except Exception:
                pass
        self._remote = None

    def set_remote(self, remote):
        self.reset_remote()
        self._remote = remote

    def _progress_for(self, label: str):
        def cb(cur, total):
            if sync.cancel_event.is_set():  # «Остановить» в очереди — прервать и текущий файл
                raise sync.PushCancelled("Отправка остановлена. Уже отправленные файлы сохранены — "
                                         "следующая отправка продолжится с этого места.")
            self.bridge.progress.emit(label, int(cur), int(total or 0))
        return cb

    def _run(self):
        asyncio.set_event_loop(asyncio.new_event_loop())
        while True:
            fn, on_ok, on_err, label = self._q.get()
            try:
                result = fn()
                self.bridge.done.emit((on_ok, on_err), result, None)
            except Exception as e:  # noqa: BLE001 — показываем пользователю
                from .. import applog
                if not getattr(e, "quiet", False):  # пауза/отмена из очереди — не ошибка
                    applog.exception(e, label or getattr(fn, "__name__", "operation"))
                if not getattr(e, "__module__", "").startswith("tgvc"):
                    # сетевые сбои: следующее обращение переподключится
                    if "connect" in str(e).lower() or isinstance(e, (ConnectionError, OSError)):
                        self.reset_remote()
                self.bridge.done.emit((on_ok, on_err), None, e)
                if is_session_lost(e):
                    self.bridge.logged_out.emit()
