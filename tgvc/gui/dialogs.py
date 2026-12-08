"""Всплывающие окна в стиле приложения вместо стандартных QMessageBox / QInputDialog.

Сигнатуры повторяют Qt (question/warning/information возвращают QMessageBox.Yes/No/Ok,
get_text/get_item — пару (значение, ok)), поэтому вызовы меняются один в один.
"""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPixmap
from PySide6.QtWidgets import (QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                               QPushButton, QVBoxLayout, QWidget)

from ..i18n import source_of, tr
from . import theme
from .painting import icon

# заголовок окна → (текст главной кнопки, опасное действие)
_ACTIONS = (
    ("Удал", "Удалить", True),
    ("Выход", "Выйти", True),
    ("Убрать", "Убрать", True),
    ("Несохран", "Продолжить", True),
    ("Незафикс", "Продолжить", True),
    ("Восстанов", "Восстановить", False),
    ("Файлы уже есть", "Заменить", True),
    ("Сброс", "Сбросить", True),
    ("Очистить", "Очистить", False),
)


def badge(kind: str, size: int = 40) -> QPixmap:
    """Круглый значок: i — информация, ! — предупреждение/ошибка, ? — вопрос, или иконка painting.icon."""
    color = {"info": theme.LINK, "question": theme.LINK, "warn": theme.YELLOW,
             "error": theme.RED, "danger": theme.RED}.get(kind, theme.LINK)
    ratio = 2
    pm = QPixmap(size * ratio, size * ratio)
    pm.setDevicePixelRatio(ratio)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    bg = QColor(color)
    bg.setAlpha(38)
    p.setPen(Qt.NoPen)
    p.setBrush(bg)
    p.drawEllipse(QRectF(0, 0, size, size))
    ch = {"info": "i", "question": "?", "warn": "!", "error": "!", "danger": "!"}.get(kind)
    if ch:
        f = QFont()
        f.setPixelSize(int(size * 0.5))
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(color))
        p.drawText(QRectF(0, 0, size, size), Qt.AlignCenter, ch)
    else:
        s = int(size * 0.5)
        p.drawPixmap(int((size - s) / 2), int((size - s) / 2), icon(kind, color, s).pixmap(s, s))
    p.end()
    return pm


class StyledDialog(QDialog):
    """Каркас: значок слева, заголовок и текст справа, кнопки снизу справа."""

    def __init__(self, parent, title: str, kind: str = "info", text: str = ""):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setMinimumWidth(460)
        self.setMaximumWidth(620)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 22, 24, 18)
        outer.setSpacing(18)
        top = QHBoxLayout()
        top.setSpacing(16)
        b = QLabel()
        b.setPixmap(badge(kind))
        b.setFixedSize(40, 40)
        top.addWidget(b, 0, Qt.AlignTop)
        self.body = QVBoxLayout()
        self.body.setSpacing(8)
        self.body.setAlignment(Qt.AlignTop)
        t = QLabel(title)
        t.setObjectName("dialogTitle")
        t.setWordWrap(True)
        self.body.addWidget(t)
        if text:
            self.add_text(text)
        top.addLayout(self.body, 1)
        outer.addLayout(top)
        self.buttons = QHBoxLayout()
        self.buttons.setSpacing(8)
        self.buttons.addStretch(1)
        outer.addLayout(self.buttons)
        self.result_value = None

    def add_text(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setObjectName("muted")
        lbl.setWordWrap(True)
        lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lbl.setMinimumWidth(340)
        self.body.addWidget(lbl)
        return lbl

    def add_widget(self, w: QWidget):
        self.body.addSpacing(4)
        self.body.addWidget(w)

    def add_button(self, text: str, value, role: str = "secondary") -> QPushButton:
        btn = QPushButton(text)
        btn.setMinimumWidth(96)
        if role in ("accent", "danger"):
            btn.setObjectName(role)
            btn.setDefault(True)
            btn.setAutoDefault(True)
        else:
            btn.setAutoDefault(False)

        def clicked():
            self.result_value = value
            self.accept() if role != "secondary" else self.reject()

        btn.clicked.connect(clicked)
        self.buttons.addWidget(btn)
        return btn


def _action_for(title: str):
    src = source_of(title)  # заголовок уже переведён — сравниваем по русскому исходнику
    for prefix, label, danger in _ACTIONS:
        if src.startswith(prefix):
            return tr(label), danger
    return tr("Да"), False


def question(parent, title: str, text: str, buttons=None, default=None) -> QMessageBox.StandardButton:
    label, danger = _action_for(title)
    d = StyledDialog(parent, title, "danger" if danger else "question", text)
    no = d.add_button(tr("Отмена") if label != tr("Да") else tr("Нет"), QMessageBox.No)
    yes = d.add_button(label, QMessageBox.Yes, "danger" if danger else "accent")
    (no if default == QMessageBox.No else yes).setFocus()
    d.exec()
    return d.result_value or QMessageBox.No


def warning(parent, title: str, text: str, *_) -> QMessageBox.StandardButton:
    is_error = source_of(title).startswith("Ошибка")
    d = StyledDialog(parent, title, "error" if is_error else "warn", text)
    want_report = []
    if is_error:  # ошибка — предложить отправить отчёт разработчику
        rep = QPushButton(tr("Сообщить о проблеме…"))
        rep.setAutoDefault(False)
        rep.clicked.connect(lambda: (want_report.append(True), d.accept()))
        d.buttons.addWidget(rep)
    d.add_button("OK", QMessageBox.Ok, "accent").setFocus()
    d.exec()
    if want_report:
        from .report_dialog import open_report
        open_report(parent, text)
    return QMessageBox.Ok


def information(parent, title: str, text: str, *_) -> QMessageBox.StandardButton:
    d = StyledDialog(parent, title, "info", text)
    d.add_button("OK", QMessageBox.Ok, "accent").setFocus()
    d.exec()
    return QMessageBox.Ok


def get_text(parent, title: str, label: str, echo=QLineEdit.Normal, text: str = "", **_) -> tuple[str, bool]:
    d = StyledDialog(parent, title, "changes", label)
    edit = QLineEdit(text)
    edit.setEchoMode(echo)
    if echo == QLineEdit.Password:
        from .common import add_reveal
        add_reveal(edit)
    edit.setObjectName("big")
    edit.selectAll()
    d.add_widget(edit)
    d.add_button(tr("Отмена"), None)
    ok = d.add_button("OK", True, "accent")
    edit.returnPressed.connect(ok.click)
    edit.setFocus()
    accepted = d.exec() == QDialog.Accepted
    return edit.text(), accepted


def get_item(parent, title: str, label: str, items, current: int = 0, editable: bool = False,
             **_) -> tuple[str, bool]:
    d = StyledDialog(parent, title, "branch", label)
    box = QComboBox()
    box.addItems(list(items))
    box.setEditable(editable)
    box.setCurrentIndex(current)
    d.add_widget(box)
    d.add_button(tr("Отмена"), None)
    d.add_button("OK", True, "accent")
    box.setFocus()
    accepted = d.exec() == QDialog.Accepted
    return box.currentText(), accepted
