"""Панель справа от файлов проекта — как в GitHub Desktop.

Сверху — несохранённые изменения в папке и сохранение версии (описание + кнопка).
Снизу — связь с Telegram: новые версии с других компьютеров и «Скачать изменения» прямо
в папку проекта, неотправленные версии и «Отправить».
"""

import os
import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMessageBox, QPlainTextEdit, QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout)

from .. import sync
from ..i18n import plural, tr, tr_msg
from ..repo import Repo
from . import dialogs, theme
from .painting import icon

CHECK_EVERY = 180   # секунд: как часто панель сама спрашивает Telegram о новых версиях
STATUS_MARK = {"A": ("+", "GREEN", "новый"), "M": ("●", "YELLOW", "изменён"), "D": ("−", "RED", "удалён")}


def incoming_outgoing(repo: Repo, head: str | None, tip: str | None, limit: int = 30):
    """Версии из Telegram, которых нет здесь (новые сверху), и число здешних, которых нет в Telegram."""
    if not tip or tip == head or not repo.store.has(tip):
        return [], 0
    anc_head = repo.ancestors(head) if head else set()
    incoming = []
    for cid, c in repo.log(start=tip, limit=400):
        if cid not in anc_head:
            incoming.append({"id": cid, "message": c.get("message", ""), "time": c.get("time", 0),
                             "author": c.get("author", "")})
            if len(incoming) >= limit:
                break
    anc_tip = repo.ancestors(tip)
    outgoing = sum(1 for cid, _ in repo.log(start=head, limit=500) if cid not in anc_tip) if head else 0
    return incoming, outgoing


def _section(text: str) -> QLabel:
    lbl = QLabel(text.upper())
    lbl.setObjectName("sectionLabel")
    return lbl


class ChangesPanel(QFrame):
    """Живёт внутри ProjectBrowser; данные берёт из его снимка (browse_snapshot) и действует через worker."""

    toggled_check = Signal()

    def __init__(self, browser):
        super().__init__()
        self.b = browser
        self.setObjectName("changesPanel")
        self.setMinimumWidth(250)
        self._checked_at: dict[str, float] = {}
        self._checking = False
        self._auto_msg = ""
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 12, 12)
        lay.setSpacing(8)

        # ---- изменения в папке ----
        top = QHBoxLayout()
        self.title = QLabel(tr("Изменения"))
        self.title.setObjectName("cardTitle")
        top.addWidget(self.title)
        top.addStretch(1)
        more = QPushButton(tr("Подробнее"))
        more.setObjectName("flat")
        more.setToolTip(tr("Изменения по строкам и история версий"))
        more.clicked.connect(lambda: self.b.open_versions(0))
        top.addWidget(more)
        lay.addLayout(top)
        self.files = QTreeWidget()
        self.files.setObjectName("changesList")
        self.files.setHeaderHidden(True)
        self.files.setRootIsDecorated(False)
        self.files.setColumnCount(2)
        self.files.setIndentation(0)
        self.files.setUniformRowHeights(True)
        self.files.itemDoubleClicked.connect(self._open_item)
        lay.addWidget(self.files, 3)
        self.no_changes = QLabel(tr("Нет несохранённых изменений.\nПравьте файлы в папке проекта — "
                                    "изменения появятся здесь."))
        self.no_changes.setObjectName("muted")
        self.no_changes.setWordWrap(True)
        self.no_changes.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.no_changes, 3)
        self.message = QLineEdit()
        self.message.setObjectName("search")
        self.message.returnPressed.connect(self.commit)
        lay.addWidget(self.message)
        self.details = QPlainTextEdit()
        self.details.setPlaceholderText(tr("Описание (необязательно)"))
        self.details.setFixedHeight(58)
        lay.addWidget(self.details)
        self.btn_commit = QPushButton()
        self.btn_commit.setObjectName("accent")
        self.btn_commit.clicked.connect(self.commit)
        lay.addWidget(self.btn_commit)

        sep = QFrame()
        sep.setObjectName("separator")
        lay.addSpacing(4)
        lay.addWidget(sep)
        lay.addSpacing(2)

        # ---- Telegram ----
        th = QHBoxLayout()
        th.addWidget(_section("Telegram"))
        th.addStretch(1)
        self.btn_check = QPushButton(tr("Проверить"))
        self.btn_check.setObjectName("flat")
        self.btn_check.setToolTip(tr("Спросить Telegram, есть ли новые версии с других компьютеров"))
        self.btn_check.clicked.connect(lambda: self.check(manual=True))
        th.addWidget(self.btn_check)
        lay.addLayout(th)
        self.state = QLabel()
        self.state.setWordWrap(True)
        self.state.setObjectName("cardTitle")
        lay.addWidget(self.state)
        self.state_sub = QLabel()
        self.state_sub.setObjectName("muted")
        self.state_sub.setWordWrap(True)
        lay.addWidget(self.state_sub)
        self.incoming = QListWidget()
        self.incoming.setObjectName("changesList")
        self.incoming.setFocusPolicy(Qt.NoFocus)
        self.incoming.setSelectionMode(QListWidget.NoSelection)
        lay.addWidget(self.incoming, 2)
        self.btn_pull = QPushButton()
        self.btn_pull.setIcon(icon("download", "#ffffff", 16))
        self.btn_pull.setObjectName("accent")
        self.btn_pull.clicked.connect(lambda: self.pull())
        lay.addWidget(self.btn_pull)
        self.btn_push = QPushButton()
        self.btn_push.setIcon(icon("upload", theme.TEXT, 16))
        self.btn_push.clicked.connect(lambda: self.b._remote_op("push"))
        lay.addWidget(self.btn_push)

        self.timer = QTimer(self)
        self.timer.setInterval(15000)
        self.timer.timeout.connect(self._auto_check)
        self.timer.start()
        self.update_from(None)

    # ---- данные ------------------------------------------------------------------------------

    def update_from(self, snap: dict | None):
        snap = snap or {}
        changes = snap.get("changes", [])
        merge = bool(snap.get("merge_head"))
        n = len(changes)
        self.title.setText(tr("Изменения") + (f" ({n})" if n else ""))
        key = tuple(map(tuple, changes))
        if key != getattr(self, "_files_key", None):
            self._files_key = key
            self.files.clear()
            for st, path in changes:
                mark, color, word = STATUS_MARK.get(st, ("?", "MUTED", ""))
                it = QTreeWidgetItem([mark, path])
                it.setForeground(0, QColor(getattr(theme, color)))
                it.setTextAlignment(0, Qt.AlignCenter)
                it.setToolTip(1, f"{path}  ·  {tr(word)}")
                it.setData(0, Qt.UserRole, (st, path))
                self.files.addTopLevelItem(it)
            self.files.setColumnWidth(0, 22)
        self.files.setVisible(bool(changes))
        self.no_changes.setVisible(not changes)
        names = [p.rsplit("/", 1)[-1] for _, p in changes]
        self._auto_msg = tr("Изменено: {files}", files=", ".join(names[:5]) + (
            tr(" и ещё {n}", n=len(names) - 5) if len(names) > 5 else "")) if names else ""
        self.message.setPlaceholderText(self._auto_msg or tr("Описание версии"))
        from .versions import auto_push
        can_commit = bool(changes) and bool(snap.get("branch")) or merge
        self.btn_commit.setEnabled(can_commit)
        self.btn_commit.setText(tr("Сохранить и отправить") if auto_push() and snap.get("pushed", True)
                                else tr("Сохранить версию"))
        self.btn_commit.setToolTip(tr("Сохранить состояние папки как новую версию") if can_commit else
                                   tr("Нечего сохранять") if snap.get("branch") else
                                   tr("Открыта старая версия — выберите ветку, чтобы сохранять"))
        self._update_remote(snap)

    def _update_remote(self, snap: dict):
        state = snap.get("state", "empty")
        incoming = snap.get("incoming", [])
        outgoing = snap.get("outgoing", 0)
        pushed = snap.get("pushed", False)
        root = self.b.root
        checked = self._checked_at.get(root or "")
        texts = {
            "empty": (tr("Версий пока нет"), theme.MUTED),
            "local": (tr("Проект ещё не отправлен в Telegram"), theme.YELLOW),
            "synced": (tr("Всё синхронизировано"), theme.GREEN),
            "ahead": (tr("Есть неотправленные версии"), theme.YELLOW),
            "behind": (tr("В Telegram есть новые версии"), theme.LINK),
            "diverged": (tr("Новые версии и здесь, и в Telegram"), theme.RED),
            "detached": (tr("Открыта старая версия"), theme.YELLOW),
        }
        text, color = texts.get(state, ("", theme.MUTED))
        self.state.setText(text)
        self.state.setStyleSheet(f"color: {color};")
        when = datetime.fromtimestamp(checked).strftime("%H:%M") if checked else ""
        if self._checking:
            sub = tr("Проверка Telegram…")
        elif state in ("behind", "diverged") and incoming:
            sub = tr("С других компьютеров: {n}. «Скачать» сохранит их в папку проекта.",
                     n=plural(len(incoming), "версия|версии|версий"))
        elif pushed and when:
            sub = tr("Проверено в {time}", time=when)
        elif not pushed and state != "empty":
            sub = tr("Отправьте проект, чтобы он был доступен на других компьютерах.")
        else:
            sub = ""
        self.state_sub.setText(sub)
        self.state_sub.setVisible(bool(sub))
        ids = tuple(c["id"] for c in incoming)
        if ids != getattr(self, "_inc_key", None):
            self._inc_key = ids
            self.incoming.clear()
            for c in incoming:
                t = datetime.fromtimestamp(c["time"]).strftime("%d.%m %H:%M") if c["time"] else ""
                msg = (c["message"] or "").splitlines()[0] if c["message"] else tr("без описания")
                it = QListWidgetItem(icon("download", theme.LINK, 14), f"{msg}\n{t}  ·  {c['author']}")
                it.setToolTip(f"{c['message']}\n{c['id'][:10]}  ·  {t}  ·  {c['author']}")
                it.setSizeHint(QSize(0, 40))
                self.incoming.addItem(it)
        self.incoming.setVisible(bool(incoming))
        behind = state in ("behind", "diverged")
        self.btn_pull.setVisible(behind)
        self.btn_pull.setText("  " + (tr("Скачать изменения ({n})", n=len(incoming)) if incoming
                                      else tr("Скачать изменения")))
        self.btn_pull.setToolTip(tr("Скачать новые версии из Telegram в папку проекта: {path}", path=root or ""))
        self.btn_push.setVisible(state in ("ahead", "local") and bool(snap.get("branch")))
        self.btn_push.setText("  " + (tr("Отправить в Telegram ({n})", n=outgoing) if outgoing
                                      else tr("Отправить в Telegram")))
        self.btn_check.setVisible(pushed)
        self.btn_check.setEnabled(not self._checking)

    # ---- действия -----------------------------------------------------------------------------

    def _open_item(self, item, _col):
        st, path = item.data(0, Qt.UserRole)
        if st != "D" and self.b.root:
            p = Path(self.b.root) / path
            if p.exists():
                os.startfile(str(p))

    def _message_text(self) -> str:
        msg = self.message.text().strip() or self._auto_msg
        extra = self.details.toPlainText().strip()
        return msg + ("\n\n" + extra if extra else "")

    def commit(self, then=None):
        """Сохранить версию (и отправить, если включено) — с описанием из полей панели."""
        if not self.btn_commit.isEnabled() or not self.b.root:
            return
        from .versions import auto_push
        root, msg = self.b.root, self._message_text()
        push = auto_push() and then is None and (self.b.snap or {}).get("pushed", True)
        self.btn_commit.setEnabled(False)
        worker = self.b.worker

        def fn():
            repo = Repo(Path(root))
            cid = repo.commit(msg)
            if not cid:
                return tr("Изменений нет.")
            text = tr("Версия {id} сохранена.", id=cid[:10])
            if push and repo.branch:
                r, c = worker.remote_and_key()
                text += " " + tr_msg(sync.push(repo, r, c, log=lambda *_: None))
            return text

        def ok(text):
            self.message.clear()
            self.details.clear()
            self.b._done(text)
            if then:
                then()

        def fail(e):
            self.btn_commit.setEnabled(True)
            self.b._error(e)

        worker.submit(fn, ok, fail, tr("Сохранение версии…"))

    def pull(self, after: str = "pull"):
        """Скачать новые версии из Telegram прямо в папку проекта (свои изменения — сначала сохранить)."""
        snap = self.b.snap or {}
        if snap.get("changes"):
            r = dialogs.question(
                self, tr("Скачать изменения"),
                tr("В папке есть несохранённые изменения ({n}). Сначала сохранить их как версию, "
                   "а потом скачать новые версии из Telegram?", n=len(snap["changes"])) + "\n\n"
                + tr("Если одни и те же места изменены и здесь, и на другом компьютере, T-Hub покажет конфликты."),
                QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Yes)
            if r != QMessageBox.Yes:
                return
            self.commit(then=lambda: self.b._remote_op(after))
            return
        self.b._remote_op(after)

    def check(self, manual: bool = False):
        """Спросить Telegram о новых версиях: скачиваются только описания версий, файлы в папке не меняются."""
        root = self.b.root
        snap = self.b.snap or {}
        if not root or self._checking or not snap.get("pushed"):
            return
        if not self.window().isVisible():  # окно скрыто до входа; после показа проверит _auto_check
            return
        self._checking = True
        self._update_remote(snap)
        worker = self.b.worker

        def fn():
            repo = Repo(Path(root))
            r, c = worker.remote_and_key()
            sync.fetch(repo, r, c, log=lambda *_: None)

        def ok(_):
            self._checking = False
            self._checked_at[root] = time.time()
            self.b.refresh()

        def err(e):
            self._checking = False
            self._update_remote(self.b.snap or {})
            if manual:
                self.b._error(e)

        worker.submit(fn, ok, err, tr("Проверка Telegram…") if manual else "")

    def _auto_check(self):
        root = self.b.root
        if not root or not self.isVisible() or not self.b.worker.idle:
            return
        if not self.window().isActiveWindow() and QApplication.instance() is not None:
            return
        if time.time() - self._checked_at.get(root, 0) >= CHECK_EVERY:
            self.check()
