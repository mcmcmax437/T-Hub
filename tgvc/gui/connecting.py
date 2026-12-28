"""Маленькое окно «Подключение к Telegram…» при запуске: главное окно с проектами появляется только после
подтверждения входа, а при плохой связи пользователь сам решает, открыть ли проекты без Telegram."""

import os

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QLabel, QProgressBar, QPushButton, QVBoxLayout, QWidget

from ..i18n import tr
from .common import APP_NAME

SHOW_AFTER_MS = 700        # обычно ответ приходит раньше — окно не мелькает
OFFLINE_AFTER_MS = 6000    # когда предложить работу без связи


class ConnectingWindow(QWidget):
    offline = Signal()
    closed = Signal()      # окно закрыл пользователь

    def __init__(self):
        super().__init__()
        self.setObjectName("page")
        self.setAttribute(Qt.WA_StyledBackground)
        self.setWindowTitle(APP_NAME)
        self.setFixedSize(360, 250)
        self._finished = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(32, 28, 32, 24)
        lay.setSpacing(12)
        logo = QLabel()
        pm = QPixmap(os.path.join(os.path.dirname(__file__), "icon.png"))
        if not pm.isNull():
            pm = pm.scaled(112, 112, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            pm.setDevicePixelRatio(2)
            logo.setPixmap(pm)
        lay.addWidget(logo, 0, Qt.AlignHCenter)
        self.text = QLabel(tr("Подключение к Telegram…"))
        self.text.setAlignment(Qt.AlignCenter)
        self.text.setWordWrap(True)
        lay.addWidget(self.text)
        bar = QProgressBar()
        bar.setTextVisible(False)
        bar.setFixedHeight(6)
        bar.setRange(0, 0)
        lay.addWidget(bar)
        lay.addStretch(1)
        self.btn = QPushButton(tr("Работать без связи"))
        self.btn.setMinimumHeight(36)
        self.btn.clicked.connect(self.offline.emit)
        self.btn.setVisible(False)
        lay.addWidget(self.btn)
        self._show = QTimer(self, singleShot=True, interval=SHOW_AFTER_MS)
        self._show.timeout.connect(self.show)
        self._offer = QTimer(self, singleShot=True, interval=OFFLINE_AFTER_MS)
        self._offer.timeout.connect(self._offer_offline)

    def show_later(self):
        self._show.start()
        self._offer.start()

    def _offer_offline(self):
        self.text.setText(tr("Telegram долго не отвечает. Можно подождать или открыть проекты без связи."))
        self.btn.setVisible(True)

    def finish(self):
        self._finished = True
        self._show.stop()
        self._offer.stop()
        self.close()

    def closeEvent(self, e):
        super().closeEvent(e)
        if not self._finished:
            self.closed.emit()
