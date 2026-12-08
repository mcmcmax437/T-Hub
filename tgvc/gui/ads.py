"""Лёгкий рекламный баннер в боковой панели и окно T-Hub Pro (убрать рекламу)."""

import random
import threading

from PySide6.QtCore import QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QToolButton, QVBoxLayout,
                               QWidget)

from .. import i18n, monetization as mz
from ..i18n import tr
from . import dialogs, theme
from .painting import icon


class _Bg(QObject):
    done = Signal(object, object, object)  # callback, результат, ошибка


_bg = None


def run_bg(fn, on_done):
    """Сеть для рекламы и лицензий — в отдельном потоке, не в очереди отправки файлов."""
    global _bg
    if _bg is None:
        _bg = _Bg()
        _bg.done.connect(lambda cb, res, err: cb(res, err))

    def work():
        try:
            res, err = fn(), None
        except Exception as e:  # noqa: BLE001
            res, err = None, e
        _bg.done.emit(on_done, res, err)

    threading.Thread(target=work, daemon=True).start()


def house_banners() -> list[dict]:
    return [{**b, "title": tr(b["title"]), "text": tr(b["text"])} for b in mz.HOUSE_BANNERS]


class AdBanner(QFrame):
    """Текстовый баннер: заголовок, строка текста, метка «Реклама» и крестик (скрыть до перезапуска)."""
    pro_requested = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("adBanner")
        self.setCursor(Qt.PointingHandCursor)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 8, 6, 8)
        lay.setSpacing(10)
        self.ic = QLabel()
        self.ic.setFixedSize(20, 20)
        lay.addWidget(self.ic, 0, Qt.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(1)
        top = QHBoxLayout()
        top.setSpacing(6)
        self.title = QLabel()
        self.title.setStyleSheet("font-weight: 600;")
        top.addWidget(self.title, 1)
        tag = QLabel(tr("Реклама"))
        tag.setObjectName("adTag")
        top.addWidget(tag, 0, Qt.AlignTop)
        col.addLayout(top)
        self.text = QLabel()
        self.text.setObjectName("muted")
        self.text.setWordWrap(True)
        self.text.setStyleSheet("font-size: 8.5pt;")
        col.addWidget(self.text)
        self.remove = QLabel(f"<a href='#' style='color:{theme.LINK}; text-decoration:none'>{tr('Убрать рекламу')}</a>")
        self.remove.setStyleSheet("font-size: 8.5pt;")
        self.remove.linkActivated.connect(lambda _: self.pro_requested.emit())
        col.addWidget(self.remove)
        lay.addLayout(col, 1)
        close = QToolButton()
        close.setText("×")
        close.setToolTip(tr("Скрыть до перезапуска"))
        close.setAutoRaise(True)
        close.setFixedSize(20, 20)
        close.setProperty("noRipple", True)
        close.setStyleSheet(f"QToolButton {{ border: none; background: transparent; color: {theme.MUTED}; "
                            f"font-size: 12pt; padding: 0; }} QToolButton:hover {{ color: {theme.TEXT}; }}")
        close.clicked.connect(self.dismiss)
        lay.addWidget(close, 0, Qt.AlignTop)

        self.banners = house_banners()
        self.current = None
        self.dismissed = False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.rotate)
        self.timer.start(45_000)
        self.rotate()
        run_bg(lambda: mz.load_feed(i18n.current), self._feed_loaded)

    def _feed_loaded(self, res, err):
        if err or not res:
            return
        banners, rotate = res
        if banners:
            self.banners = banners + house_banners()
            self.timer.start(rotate * 1000)
            self.rotate()

    def rotate(self):
        choices = [b for b in self.banners if b is not self.current] or self.banners
        self.current = random.choice(choices)
        b = self.current
        self.title.setText(b["title"])
        self.text.setText(b.get("text", ""))
        self.text.setVisible(bool(b.get("text")))
        self.ic.setPixmap(icon(b.get("icon") or "info", theme.LINK, 20).pixmap(20, 20))
        self.remove.setVisible(b.get("url") != "action:pro")
        self.setToolTip(b["url"] if b["url"].startswith("https://") else "")

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.current:
            url = self.current["url"]
            if url == "action:pro":
                self.pro_requested.emit()
            elif url.startswith("https://"):
                QDesktopServices.openUrl(QUrl(url))
        super().mouseReleaseEvent(e)

    def dismiss(self):
        self.dismissed = True
        self.hide()

    def refresh_visibility(self):
        self.setVisible(not self.dismissed and not mz.is_pro())


class ProDialog(dialogs.StyledDialog):
    """Убрать рекламу: подписка или разовая покупка, затем ввод ключа из письма."""
    activated = Signal()

    def __init__(self, parent):
        super().__init__(parent, tr("T-Hub Pro — без рекламы"), "star")
        self.setMinimumWidth(520)
        lic = mz.load_license()
        if mz.is_pro(lic):
            self.add_text(self._status_text(lic))
        else:
            self.add_text(tr("Поддержите разработку и уберите рекламу. Все функции T-Hub остаются "
                             "бесплатными — Pro только отключает баннеры."))
        plans = QWidget()
        pl = QHBoxLayout(plans)
        pl.setContentsMargins(0, 6, 0, 0)
        pl.setSpacing(8)
        for label, price, url in ((tr("Подписка"), mz.STORE["price_monthly"], mz.STORE["checkout_monthly"]),
                                  (tr("Навсегда"), mz.STORE["price_lifetime"], mz.STORE["checkout_lifetime"])):
            b = QPushButton(f"{label}  ·  {price}" if price else label)
            b.setMinimumHeight(38)
            b.setEnabled(bool(url))
            if not url:
                b.setToolTip(tr("Оплата скоро будет доступна"))
            b.clicked.connect(lambda _=False, u=url: QDesktopServices.openUrl(QUrl(u)))
            pl.addWidget(b, 1)
        self.add_widget(plans)
        if not (mz.STORE["checkout_monthly"] or mz.STORE["checkout_lifetime"]):
            note = self.add_text(tr("Оплата скоро будет доступна."))
            note.setStyleSheet("font-size: 8.5pt;")
        key_lbl = QLabel(tr("Уже купили? Введите ключ из письма:"))
        key_lbl.setObjectName("fieldLabel")
        self.add_widget(key_lbl)
        row = QHBoxLayout()
        self.key = QLineEdit()
        self.key.setObjectName("big")
        self.key.setPlaceholderText("XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX")
        row.addWidget(self.key, 1)
        self.btn_activate = QPushButton(tr("Активировать"))
        self.btn_activate.setObjectName("accent")
        self.btn_activate.clicked.connect(self._activate)
        self.key.returnPressed.connect(self._activate)
        row.addWidget(self.btn_activate)
        box = QWidget()
        box.setLayout(row)
        row.setContentsMargins(0, 0, 0, 0)
        self.add_widget(box)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.hide()
        self.add_widget(self.status)
        self.add_button(tr("Закрыть"), None)

    @staticmethod
    def _status_text(lic: dict) -> str:
        if lic.get("expires_at"):
            from datetime import datetime
            return tr("Pro активен до {date}. Спасибо за поддержку!",
                      date=datetime.fromtimestamp(lic["expires_at"]).strftime("%d.%m.%Y"))
        return tr("Pro активен навсегда. Спасибо за поддержку!")

    def _activate(self):
        key = self.key.text()
        self.btn_activate.setEnabled(False)
        self.status.setStyleSheet(f"color: {theme.MUTED};")
        self.status.setText(tr("Проверка ключа…"))
        self.status.show()

        def done(lic, err):
            self.btn_activate.setEnabled(True)
            if err:
                self.status.setStyleSheet(f"color: {theme.RED};")
                self.status.setText(tr_license(err))
                return
            self.status.setStyleSheet(f"color: {theme.GREEN};")
            self.status.setText(self._status_text(lic))
            from .. import telemetry
            telemetry.track("pro_activated")
            self.activated.emit()

        run_bg(lambda: mz.activate(key), done)


def tr_license(err: Exception) -> str:
    from ..i18n import tr_msg
    return tr_msg(str(err)) if isinstance(err, mz.LicenseError) else str(err)
