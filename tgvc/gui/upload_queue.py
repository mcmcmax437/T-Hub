"""Очередь отправки: сколько файлов уже ушло в Telegram и какие ещё остались (по клику внизу слева)."""

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QFrame, QLabel, QListWidget, QListWidgetItem, QProgressBar, QPushButton, QVBoxLayout

from .. import sync
from ..i18n import tr
from . import theme
from .common import human_size
from .painting import icon

MAX_ROWS = 2000  # больше строк список не показывает (счётчик остаётся точным)


def summary(status: dict) -> str:
    left = status["total"] - status["done"]
    return tr("Файлы: {done} из {total} · осталось {left}", done=status["done"], total=status["total"], left=left)


class UploadQueuePopup(QFrame):
    """Всплывающая панель над полосой прогресса; обновляется на лету, пока открыта."""

    def __init__(self, parent):
        super().__init__(parent, Qt.Popup)
        self.setObjectName("uploadQueue")
        self.setFixedSize(360, 420)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(6)
        self.title = QLabel()
        self.title.setObjectName("cardTitle")
        lay.addWidget(self.title)
        self.sub = QLabel()
        self.sub.setObjectName("muted")
        self.sub.setWordWrap(True)
        lay.addWidget(self.sub)
        self.bar = QProgressBar()
        self.bar.setFixedHeight(6)
        self.bar.setTextVisible(False)
        lay.addWidget(self.bar)
        lay.addSpacing(4)
        self.list = QListWidget()
        self.list.setObjectName("queueList")
        self.list.setFocusPolicy(Qt.NoFocus)
        lay.addWidget(self.list, 1)
        self.stop = QPushButton(tr("Остановить отправку"))
        self.stop.setObjectName("dangerOutline")
        self.stop.setToolTip(tr("Уже отправленные файлы сохранятся — следующая отправка продолжится с этого места"))
        self.stop.clicked.connect(self._stop)
        lay.addWidget(self.stop)
        self._file_icon = icon("upload", theme.MUTED, 16)
        self._up_icon = icon("upload", theme.LINK, 16)

    def _stop(self):
        sync.cancel_event.set()
        self.stop.setEnabled(False)
        self.stop.setText(tr("Остановка…"))

    def set_status(self, status: dict | None):
        stopping = sync.cancel_event.is_set()
        self.stop.setVisible(bool(status))
        self.stop.setEnabled(not stopping)
        self.stop.setText(tr("Остановка…") if stopping else tr("Остановить отправку"))
        if not status:
            self.title.setText(tr("Отправка завершена"))
            self.sub.setText("")
            self.bar.setRange(0, 1)
            self.bar.setValue(1)
            self.list.clear()
            return
        left = status["total"] - status["done"]
        self.title.setText(tr("Отправка «{project}»", project=status["project"]))
        self.sub.setText(summary(status))
        self.bar.setRange(0, max(1, status["total"]))
        self.bar.setValue(status["done"])
        self.list.setUpdatesEnabled(False)
        self.list.clear()
        current = status.get("current")
        for path, size in status["remaining"][:MAX_ROWS]:
            it = QListWidgetItem(self._up_icon if path == current else self._file_icon,
                                 f"{path}   ·   {human_size(size)}")
            if path == current:
                it.setToolTip(tr("Отправляется сейчас"))
                f = it.font()
                f.setBold(True)
                it.setFont(f)
            self.list.addItem(it)
        if left > MAX_ROWS:
            self.list.addItem(tr("…и ещё {n}", n=left - MAX_ROWS))
        self.list.setUpdatesEnabled(True)

    def show_above(self, anchor):
        """Открыть над виджетом anchor (полоса прогресса внизу боковой панели)."""
        top_left = anchor.mapToGlobal(QPoint(0, 0))
        self.move(top_left.x(), top_left.y() - self.height() - 8)
        self.show()
