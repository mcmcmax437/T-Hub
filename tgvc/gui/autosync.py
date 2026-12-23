"""Автосинхронизация папок: изменения на компьютере сами сохраняются и уходят в Telegram.

Включается значком на карточке проекта. Раз в несколько секунд проверяются все такие проекты
(открыт проект или нет). Изменения сохраняются, когда файлы перестали меняться (не во время
записи большого файла), затем версия отправляется в Telegram. Если отправка не удалась —
повтор через минуту; уже отправленное не теряется (докачка).
"""

import time
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal

from .. import config, sync
from ..i18n import tr
from ..repo import Repo

CHECK_MS = 4000      # как часто проверять папки
QUIET = 5.0          # с — сколько файлы должны не меняться, прежде чем сохранить версию
RETRY = 60.0         # с — пауза после ошибки отправки


def enabled() -> list[str]:
    """Проекты с автосинхронизацией — только текущего аккаунта: чужие нельзя отправлять в это «Избранное»."""
    cfg = config.load_config()
    return config.own_projects(cfg.get("autosync", []), cfg)


def is_enabled(path: str) -> bool:
    return path in enabled()


def set_enabled(path: str, on: bool) -> None:
    cfg = config.load_config()
    paths = [p for p in cfg.get("autosync", []) if p != path]
    if on:
        paths.append(path)
    cfg["autosync"] = paths
    config.save_config(cfg)


def _names(paths: list[str], n: int = 3) -> str:
    names = [p.rsplit("/", 1)[-1] for p in paths]
    return ", ".join(names[:n]) + (tr(" и ещё {n}", n=len(names) - n) if len(names) > n else "")


class AutoSync(QObject):
    synced = Signal(str, str)   # путь проекта, сообщение — после сохранения / отправки
    failed = Signal(str, str)   # путь проекта, текст ошибки

    def __init__(self, worker, parent=None):
        super().__init__(parent)
        self.worker = worker
        self._pending: dict[str, tuple] = {}   # путь → (отпечаток изменений, когда замечены)
        self._retry_at: dict[str, float] = {}
        self._running = False
        self.timer = QTimer(self)
        self.timer.setInterval(CHECK_MS)
        self.timer.timeout.connect(self.tick)
        self.timer.start()

    def tick(self):
        if self._running or not self.worker.idle:
            return  # не мешаем ручным операциям и отправкам
        paths = [p for p in enabled() if Path(p, ".tgvc").is_dir()]
        if not paths:
            return
        self._running = True
        self.worker.submit(lambda: self._check(paths), self._done, self._fail)

    def _done(self, results):
        self._running = False
        for path, ok, text in results:
            (self.synced if ok else self.failed).emit(path, text)

    def _fail(self, e):
        self._running = False

    # ---- фоновый поток -----------------------------------------------------------------

    def _check(self, paths: list[str]) -> list[tuple[str, bool, str]]:
        out = []
        now = time.monotonic()
        for path in paths:
            if self._retry_at.get(path, 0) > now:
                continue
            try:
                res = self._sync_one(path, now)
                if res:
                    out.append((path, True, res))
            except Exception as e:  # noqa: BLE001 — один проект не мешает остальным
                self._retry_at[path] = now + RETRY
                from .common import friendly_error
                out.append((path, False, friendly_error(e)))
        return out

    def _sync_one(self, path: str, now: float) -> str | None:
        repo = Repo(Path(path))
        if not repo.branch or repo.cfg.get("merge_head"):
            return None
        old, new = repo.head_flat(), repo.hash_worktree(write=False)
        changed = sorted(p for p in set(old) | set(new) if old.get(p, (None,))[0] != new.get(p, (None,))[0])
        name = repo.cfg.get("name", Path(path).name)
        if changed:
            sig = tuple((p, new.get(p, (None,))[0]) for p in changed)
            seen = self._pending.get(path)
            if not seen or seen[0] != sig:
                self._pending[path] = (sig, now)  # ждём, пока файлы перестанут меняться
                return None
            if now - seen[1] < QUIET:
                return None
            self._pending.pop(path, None)
            cid = repo.commit(tr("Автосохранение: {files}", files=_names(changed)))
            if not cid:
                return None
            text = tr("«{name}»: сохранено {files}", name=name, files=_names(changed, 2))
        elif repo.sync_state() in ("local", "ahead"):
            text = tr("«{name}»: отправка продолжена", name=name)  # прошлый раз не отправилось
        else:
            self._pending.pop(path, None)
            return None
        r, c = self.worker.remote_and_key()
        sync.push(repo, r, c, log=lambda *_: None)
        self._retry_at.pop(path, None)
        return text + " " + tr("и отправлено в Telegram.")
