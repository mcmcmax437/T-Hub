"""Окно «Сообщить о проблеме»: описание, контакт (по желанию), журнал (по желанию) → разработчику."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLineEdit, QPlainTextEdit, QPushButton

from .. import applog, report
from ..i18n import tr
from . import dialogs


class ReportDialog(dialogs.StyledDialog):
    def __init__(self, parent=None, context: str = ""):
        super().__init__(parent, tr("Сообщить о проблеме"), "warn",
                         tr("Опишите, что случилось и что вы делали перед этим. Отчёт получит разработчик T-Hub."))
        self.setMinimumWidth(560)
        self.context = context
        self.text = QPlainTextEdit()
        self.text.setObjectName("reportText")
        self.text.setPlaceholderText(tr("Например: нажал «Синхронизировать», появилась ошибка, файлы не отправились."))
        self.text.setMinimumHeight(130)
        self.add_widget(self.text)
        self.contact = QLineEdit()
        self.contact.setObjectName("big")
        self.contact.setMaxLength(100)
        self.contact.setPlaceholderText(tr("Как с вами связаться (необязательно): @тег в Telegram или e-mail"))
        self.add_widget(self.contact)
        row = QHBoxLayout()
        row.setContentsMargins(0, 4, 0, 0)
        self.with_log = QCheckBox(tr("Приложить журнал приложения"))
        self.with_log.setChecked(True)
        row.addWidget(self.with_log)
        view = QPushButton(tr("Посмотреть"))
        view.setObjectName("listLink")
        view.setCursor(Qt.PointingHandCursor)
        view.clicked.connect(self._show_log)
        row.addWidget(view)
        row.addStretch(1)
        self.body.addLayout(row)
        if context:
            self.add_text(tr("К отчёту будет приложен текст ошибки:") + "\n" + context[:300])
        note = self.add_text(tr("Также отправятся версия T-Hub и Windows, язык и тема. В журнале могут быть названия "
                                "файлов и папок; домашняя папка и имя пользователя Windows скрыты.") + "\n"
                             + report.system_info())
        note.setStyleSheet("font-size: 8.5pt;")
        self.status = self.add_text("")
        self.status.hide()
        cancel = QPushButton(tr("Отмена"))
        cancel.setMinimumWidth(96)
        cancel.setAutoDefault(False)
        cancel.clicked.connect(self.reject)
        self.btn_send = QPushButton(tr("Отправить"))
        self.btn_send.setObjectName("accent")
        self.btn_send.setMinimumWidth(110)
        self.btn_send.clicked.connect(self._send)
        self.buttons.addWidget(cancel)
        self.buttons.addWidget(self.btn_send)
        self.text.setFocus()
        self.sent_id = None

    def _show_log(self):
        d = dialogs.StyledDialog(self, tr("Журнал приложения"), "info",
                                 tr("Так журнал будет выглядеть в отчёте (последние записи)."))
        d.setMinimumWidth(720)
        view = QPlainTextEdit(applog.tail() or tr("Журнал пуст."))
        view.setReadOnly(True)
        view.setLineWrapMode(QPlainTextEdit.NoWrap)
        view.setMinimumHeight(360)
        d.add_widget(view)
        d.add_button("OK", True, "accent")
        view.moveCursor(view.textCursor().End)
        d.exec()

    def _set_status(self, text: str, error: bool = False):
        from . import theme
        self.status.setText(text)
        self.status.setStyleSheet(f"color: {theme.RED if error else theme.MUTED};")
        self.status.setVisible(bool(text))

    def _send(self):
        text = self.text.toPlainText().strip()
        if len(text) < 5:
            self._set_status(tr("Опишите проблему хотя бы парой слов."), True)
            self.text.setFocus()
            return
        payload = report.build(text, self.contact.text(), self.context, self.with_log.isChecked())
        self.btn_send.setEnabled(False)
        self._set_status(tr("Отправка…"))
        from .ads import run_bg

        def done(rid, err):
            self.btn_send.setEnabled(True)
            if err:
                self._set_status(str(err), True)
                return
            from .. import telemetry
            telemetry.track("report_sent", log=self.with_log.isChecked())
            self.sent_id = rid
            self.accept()
            dialogs.information(self.parent(), tr("Отчёт отправлен"),
                                tr("Спасибо! Отчёт №{n} получен — разработчик разберётся с проблемой.", n=rid))

        run_bg(lambda: report.send(payload), done)


def open_report(parent=None, context: str = "") -> None:
    ReportDialog(parent, context).exec()
