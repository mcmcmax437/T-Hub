"""Очередь загрузок и скачиваний «Хранилища»: по одному файлу, с паузой, продолжением и отменой.

Файлы передаются по очереди в фоновом потоке (worker). Остановить идущую передачу можно в любой
момент: обратный вызов прогресса бросает TransferStopped, и Telethon прерывает обмен.
Telegram не умеет докачивать один файл с середины, поэтому «Продолжить» начинает файл заново,
а недоотправленные части загрузки удаляются из «Избранного» сразу (storage.upload).
"""

import itertools
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QObject, QPoint, QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QProgressBar,
                               QPushButton, QToolButton, QVBoxLayout, QWidget)

from .. import storage
from ..i18n import tr
from . import theme
from .common import friendly_error, human_size
from .painting import icon

QUEUED, ACTIVE, PAUSED, DONE, ERROR, CANCELLED = "queued", "active", "paused", "done", "error", "cancelled"
OPEN_STATES = (QUEUED, ACTIVE, PAUSED, ERROR)   # ещё в работе (ошибку можно повторить)
KEEP_FINISHED = 200                              # сколько завершённых строк держать в списке


class TransferStopped(Exception):
    """Передачу остановили из очереди (пауза или отмена) — не ошибка, в журнал не пишется."""
    quiet = True


@dataclass
class Transfer:
    id: int
    kind: str                 # "up" — в хранилище, "down" — из хранилища
    name: str
    size: int
    path: str = ""            # загрузка: исходный файл
    file: object = None       # скачивание: storage.StoredFile
    dest: str = ""            # скачивание: куда сохранить
    purpose: str = ""         # "open" — открыть после скачивания, "save" — сохранить
    on_done: Callable | None = None
    state: str = QUEUED
    done_bytes: int = 0
    error: str = ""
    note: str = ""            # «уже есть в хранилище» — вместо «готово»
    stop: str | None = None   # "pause" / "cancel" — просьба остановить идущую передачу
    result: object = field(default=None, repr=False)


class TransferManager(QObject):
    """Живёт в главном потоке. changed — изменился состав/состояния, progress — байты одной передачи."""

    changed = Signal()
    progress = Signal(int)          # id передачи
    finished = Signal(object)       # Transfer, успешно завершённый
    failed = Signal(object)         # Transfer с ошибкой
    _tick = Signal(int, int, int)   # из фонового потока: id, сделано, всего

    def __init__(self, worker, parent=None):
        super().__init__(parent)
        self.worker = worker
        self.items: list[Transfer] = []
        self._ids = itertools.count(1)
        self._active: Transfer | None = None
        self._tick.connect(self._on_tick)

    # ---- состояние ----------------------------------------------------------------------------

    def get(self, tid: int) -> Transfer | None:
        return next((t for t in self.items if t.id == tid), None)

    def open_items(self) -> list[Transfer]:
        return [t for t in self.items if t.state in OPEN_STATES]

    def counts(self) -> dict:
        c = {"up": 0, "down": 0, "paused": 0, "error": 0}
        for t in self.items:
            if t.state in (QUEUED, ACTIVE):
                c[t.kind] += 1
            elif t.state == PAUSED:
                c["paused"] += 1
            elif t.state == ERROR:
                c["error"] += 1
        return c

    def has_open(self) -> bool:
        return bool(self.open_items())

    def summary(self) -> str:
        c = self.counts()
        parts = []
        if c["up"]:
            parts.append("↑ " + tr("загрузка: {n}", n=c["up"]))
        if c["down"]:
            parts.append("↓ " + tr("скачивание: {n}", n=c["down"]))
        if c["paused"]:
            parts.append(tr("на паузе: {n}", n=c["paused"]))
        if c["error"]:
            parts.append(tr("ошибки: {n}", n=c["error"]))
        return tr("Хранилище") + ": " + " · ".join(parts) if parts else ""

    # ---- постановка в очередь ----------------------------------------------------------------

    def add_uploads(self, paths: list[str]) -> list[Transfer]:
        added = []
        for p in paths:
            pth = Path(p)
            t = Transfer(next(self._ids), "up", pth.name, pth.stat().st_size if pth.is_file() else 0, path=str(pth))
            self.items.append(t)
            added.append(t)
        self._changed()
        return added

    def find_download(self, sid: str, dest: str | None = None, purpose: str | None = None) -> Transfer | None:
        """Такое же скачивание, которое ещё не закончено (двойной щелчок не ставит файл дважды)."""
        for t in self.items:
            if t.kind == "down" and t.state in OPEN_STATES and t.file is not None and t.file.sid == sid:
                if (dest and t.dest == dest) or (purpose and t.purpose == purpose):
                    return t
        return None

    def add_download(self, f, dest: str, purpose: str, on_done: Callable | None = None) -> tuple[Transfer, bool]:
        """(передача, новая ли). Если такое же скачивание уже идёт — возвращает его (на паузе — продолжает)."""
        same = self.find_download(f.sid, dest=dest, purpose=purpose if purpose == "open" else None)
        if same is not None:
            if same.state in (PAUSED, ERROR):
                self.resume(same)
            return same, False
        t = Transfer(next(self._ids), "down", f.name, f.size, file=f, dest=str(dest), purpose=purpose,
                     on_done=on_done)
        self.items.append(t)
        self._changed()
        return t, True

    # ---- управление -----------------------------------------------------------------------------

    def pause(self, t: Transfer):
        if t.state == QUEUED:
            t.state = PAUSED
        elif t.state == ACTIVE:
            t.stop = "pause"   # фоновый поток остановит передачу при следующем обновлении прогресса
        self._changed()

    def resume(self, t: Transfer):
        if t.state in (PAUSED, ERROR, CANCELLED):
            t.state, t.error, t.stop, t.done_bytes = QUEUED, "", None, 0
        elif t.state == ACTIVE and t.stop == "pause":
            t.stop = None      # передумали, пока ещё не остановилась
        self._changed()

    def cancel(self, t: Transfer):
        if t.state == ACTIVE:
            t.stop = "cancel"
        elif t.state in (QUEUED, PAUSED, ERROR):
            t.state = CANCELLED
        self._changed()

    def pause_all(self):
        for t in list(self.items):
            if t.state in (QUEUED, ACTIVE):
                self.pause(t)

    def resume_all(self):
        for t in list(self.items):
            if t.state in (PAUSED, ERROR):
                self.resume(t)

    def cancel_all(self):
        for t in list(self.items):
            if t.state in OPEN_STATES:
                self.cancel(t)

    def clear_finished(self):
        self.items = [t for t in self.items if t.state in OPEN_STATES]
        self._changed()

    # ---- выполнение -----------------------------------------------------------------------------

    def _changed(self):
        done = [t for t in self.items if t.state not in OPEN_STATES]
        if len(done) > KEEP_FINISHED:  # старые завершённые строки не копятся бесконечно
            drop = {t.id for t in done[:len(done) - KEEP_FINISHED]}
            self.items = [t for t in self.items if t.id not in drop]
        self.changed.emit()
        QTimer.singleShot(0, self._pump)

    def _pump(self):
        if self._active is not None:
            return
        t = next((x for x in self.items if x.state == QUEUED), None)
        if t is None:
            return
        self._start(t)

    def _start(self, t: Transfer):
        self._active = t
        t.state, t.stop, t.done_bytes, t.error = ACTIVE, None, 0, ""
        bridge, tick = self.worker.bridge, self._tick
        label = (tr("Загрузка {name}", name=t.name) if t.kind == "up" else tr("Скачивание {name}", name=t.name))

        def cb(cur, tot):
            if t.stop:  # просьба из очереди — прервать обмен с Telegram
                raise TransferStopped(t.stop)
            tick.emit(t.id, int(cur), int(tot or 0))
            bridge.progress.emit(label, int(cur), int(tot or 0))

        def fn():
            if t.stop:
                raise TransferStopped(t.stop)
            r, c = self.worker.remote_and_key()
            if t.kind == "up":
                def stop():
                    if t.stop:
                        raise TransferStopped(t.stop)
                bridge.progress.emit(tr("Проверка {name}", name=t.name), 0, 0)
                return storage.upload_new(r, c, t.path, cb, stop)
            return storage.download(r, c, t.file, t.dest, cb)

        self.worker.submit(fn, lambda res: self._done(t, res), lambda e: self._err(t, e), label)
        self.changed.emit()

    def _on_tick(self, tid: int, cur: int, tot: int):
        t = self.get(tid)
        if t is not None and t.state == ACTIVE:
            t.done_bytes = min(cur, tot or cur)
            self.progress.emit(tid)

    def _done(self, t: Transfer, result):
        self._active = None
        if t.stop == "cancel":  # отменили в последний момент, но файл уже передан — оставляем результат
            t.stop = None
        t.state, t.done_bytes, t.result = DONE, t.size, result
        if t.kind == "up" and isinstance(result, tuple) and not result[1]:
            t.note = tr("уже есть в хранилище — не загружен повторно")
        self.finished.emit(t)
        if t.on_done:
            t.on_done(result)
        self._changed()

    def _err(self, t: Transfer, e: Exception):
        self._active = None
        if isinstance(e, TransferStopped):
            t.state = CANCELLED if str(e) == "cancel" else PAUSED
            t.done_bytes = 0   # Telegram продолжит файл только с начала
            t.stop = None
        else:
            t.state, t.error, t.stop = ERROR, friendly_error(e), None
            self.failed.emit(t)
        self._changed()


# ---- панель очереди ---------------------------------------------------------------------------------

STATE_TEXT = {QUEUED: "в очереди", ACTIVE: "", PAUSED: "на паузе", DONE: "готово", ERROR: "ошибка",
              CANCELLED: "отменено"}


class _Row(QWidget):
    def __init__(self, popup, t: Transfer):
        super().__init__()
        self.popup, self.tid = popup, t.id
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 6, 6, 6)
        lay.setSpacing(8)
        self.ic = QLabel()
        lay.addWidget(self.ic)
        mid = QVBoxLayout()
        mid.setSpacing(3)
        self.name = QLabel()
        self.name.setObjectName("cardTitle")
        mid.addWidget(self.name)
        self.sub = QLabel()
        self.sub.setObjectName("muted")
        mid.addWidget(self.sub)
        self.bar = QProgressBar()
        self.bar.setFixedHeight(4)
        self.bar.setTextVisible(False)
        self.bar.setRange(0, 1000)
        mid.addWidget(self.bar)
        lay.addLayout(mid, 1)
        self.b_pause = self._btn(lambda: popup.toggle(self.tid))
        self.b_cancel = self._btn(lambda: popup.cancel(self.tid))
        self.b_cancel.setIcon(icon("close", theme.MUTED, 16))
        self.b_cancel.setToolTip(tr("Отменить"))
        lay.addWidget(self.b_pause)
        lay.addWidget(self.b_cancel)
        self.update_from(t)

    def _btn(self, fn) -> QToolButton:
        b = QToolButton()
        b.setObjectName("flat")
        b.setIconSize(QSize(16, 16))
        b.setFixedSize(28, 28)
        b.clicked.connect(fn)
        return b

    def update_from(self, t: Transfer):
        up = t.kind == "up"
        color = theme.RED if t.state == ERROR else theme.MUTED if t.state in (DONE, CANCELLED) else theme.LINK
        self.ic.setPixmap(icon("upload" if up else "download", color, 18).pixmap(18, 18))
        fm = self.name.fontMetrics()
        self.name.setText(fm.elidedText(t.name, Qt.ElideMiddle, 250))
        self.name.setToolTip(t.name + ("\n" + t.dest if t.dest else ""))
        size = human_size(t.size)
        if t.state == ACTIVE:
            pct = t.done_bytes * 100 // t.size if t.size else 0
            what = tr("загрузка") if up else tr("скачивание")
            text = f"{what} {pct}%  ·  {human_size(t.done_bytes)} / {size}"
            if t.stop == "pause":
                text = tr("ставится на паузу…")
            elif t.stop == "cancel":
                text = tr("отменяется…")
        elif t.state == ERROR:
            text = tr("ошибка") + ": " + t.error
        elif t.state == DONE and t.note:
            text = t.note
        else:
            text = f"{size}  ·  {tr(STATE_TEXT[t.state])}"
        self.sub.setText(self.sub.fontMetrics().elidedText(text, Qt.ElideRight, 250))
        self.sub.setToolTip(text if t.state == ERROR else "")
        self.bar.setVisible(t.state in (ACTIVE, PAUSED, QUEUED))
        self.bar.setValue(int(t.done_bytes * 1000 / t.size) if t.size and t.state == ACTIVE else 0)
        live = t.state in OPEN_STATES
        self.b_pause.setVisible(live)
        self.b_cancel.setVisible(live)
        paused = t.state in (PAUSED, ERROR) or (t.state == ACTIVE and t.stop == "pause")
        self.b_pause.setIcon(icon("play" if paused else "pause", theme.TEXT, 16))
        self.b_pause.setToolTip(tr("Повторить") if t.state == ERROR else tr("Продолжить") if paused
                                else tr("Пауза"))
        self.b_cancel.setEnabled(t.stop != "cancel")


class TransfersPopup(QFrame):
    """Список загрузок и скачиваний (по клику на блок прогресса внизу слева); обновляется на лету."""

    push_details = Signal()   # открыть очередь отправки проекта

    def __init__(self, parent, manager: TransferManager):
        super().__init__(parent, Qt.Popup)
        self.m = manager
        self.setObjectName("uploadQueue")
        self.setFixedSize(440, 480)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(6)
        self.title = QLabel(tr("Загрузки и скачивания"))
        self.title.setObjectName("cardTitle")
        lay.addWidget(self.title)
        self.sub = QLabel()
        self.sub.setObjectName("muted")
        self.sub.setWordWrap(True)
        lay.addWidget(self.sub)
        self.push = QPushButton()
        self.push.setObjectName("flat")
        self.push.setStyleSheet("text-align: left;")
        self.push.clicked.connect(lambda: (self.hide(), self.push_details.emit()))
        self.push.hide()
        lay.addWidget(self.push)
        self.list = QListWidget()
        self.list.setObjectName("queueList")
        self.list.setFocusPolicy(Qt.NoFocus)
        self.list.setSelectionMode(QListWidget.NoSelection)
        lay.addWidget(self.list, 1)
        self.empty = QLabel(tr("Сейчас ничего не загружается и не скачивается."))
        self.empty.setObjectName("muted")
        self.empty.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.empty, 1)
        btns = QHBoxLayout()
        btns.setSpacing(6)
        self.b_all = QPushButton()
        self.b_all.clicked.connect(self._toggle_all)
        self.b_cancel_all = QPushButton(tr("Отменить всё"))
        self.b_cancel_all.setObjectName("dangerOutline")
        self.b_cancel_all.clicked.connect(self.m.cancel_all)
        self.b_clear = QPushButton(tr("Очистить список"))
        self.b_clear.setObjectName("flat")
        self.b_clear.setToolTip(tr("Убрать завершённые и отменённые"))
        self.b_clear.clicked.connect(self.m.clear_finished)
        btns.addWidget(self.b_all)
        btns.addWidget(self.b_cancel_all)
        btns.addStretch(1)
        btns.addWidget(self.b_clear)
        lay.addLayout(btns)
        self._rows: dict[int, tuple[QListWidgetItem, _Row]] = {}
        self._order: list[int] | None = None
        self._push_status = None
        self.m.changed.connect(self.rebuild)
        self.m.progress.connect(self._on_progress)
        self.rebuild()

    # кнопки строк
    def toggle(self, tid: int):
        t = self.m.get(tid)
        if t is None:
            return
        if t.state in (PAUSED, ERROR) or (t.state == ACTIVE and t.stop == "pause"):
            self.m.resume(t)
        else:
            self.m.pause(t)

    def cancel(self, tid: int):
        t = self.m.get(tid)
        if t is not None:
            self.m.cancel(t)

    def _toggle_all(self):
        if any(t.state in (QUEUED, ACTIVE) and not t.stop for t in self.m.items):
            self.m.pause_all()
        else:
            self.m.resume_all()

    def set_push(self, status: dict | None):
        """Строка про отправку проекта (у неё своя очередь — sync.push)."""
        self._push_status = status
        if status:
            left = status["total"] - status["done"]
            self.push.setText("↑ " + tr("Отправка «{project}»: {done} из {total}, осталось {left}  ›",
                                        project=status["project"], done=status["done"], total=status["total"],
                                        left=left))
        self.push.setVisible(bool(status))

    def rebuild(self):
        # сначала то, что в работе, затем завершённые (новые выше)
        items = [t for t in self.m.items if t.state in OPEN_STATES] + \
                list(reversed([t for t in self.m.items if t.state not in OPEN_STATES]))
        order = [t.id for t in items]
        if order != self._order:  # изменился состав или порядок — пересобрать строки
            self._order = order
            self.list.clear()
            self._rows.clear()
            for t in items:
                row = _Row(self, t)
                it = QListWidgetItem()
                it.setSizeHint(QSize(0, 64))
                self.list.addItem(it)
                self.list.setItemWidget(it, row)
                self._rows[t.id] = (it, row)
        else:
            for t in self.m.items:
                self._rows[t.id][1].update_from(t)
        has = bool(self.m.items)
        self.list.setVisible(has)
        self.empty.setVisible(not has)
        self.sub.setText(self.m.summary().split(": ", 1)[-1] if self.m.has_open() else
                         tr("Всё готово") if has else "")
        running = any(t.state in (QUEUED, ACTIVE) and not t.stop for t in self.m.items)
        resumable = any(t.state in (PAUSED, ERROR) for t in self.m.items)
        self.b_all.setText(tr("Пауза для всех") if running else tr("Продолжить все"))
        self.b_all.setIcon(icon("pause" if running else "play", theme.TEXT, 16))
        self.b_all.setEnabled(running or resumable)
        self.b_cancel_all.setEnabled(self.m.has_open())
        self.b_clear.setEnabled(any(t.state not in OPEN_STATES for t in self.m.items))

    def _on_progress(self, tid: int):
        row = self._rows.get(tid)
        t = self.m.get(tid)
        if row and t:
            row[1].update_from(t)

    def show_above(self, anchor):
        top_left = anchor.mapToGlobal(QPoint(0, 0))
        self.move(top_left.x(), top_left.y() - self.height() - 8)
        self.rebuild()
        self.show()
