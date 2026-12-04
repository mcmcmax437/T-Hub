"""Тёмная тема в духе IDE (нейтральный серый, белый текст, один синий акцент): палитра Qt + таблица стилей."""

import sys

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

BG = "#1e1e1e"
SIDEBAR = "#181818"
CARD = "#252526"
CARD_HOVER = "#2d2d2f"
SELECTED = "#37373d"
BORDER = "#333336"
BORDER_STRONG = "#45454a"
INPUT = "#2a2a2c"
PREVIEW = "#1b1b1c"
TEXT = "#e4e4e4"
MUTED = "#8f8f94"
DISABLED = "#5c5c62"
ACCENT = "#0a74da"
ACCENT_HOVER = "#1d84e6"
LINK = "#4daafc"
GREEN = "#4ec27a"
YELLOW = "#d7a542"
RED = "#e06060"
STAR = "#e2c08d"

# цвета папок проектов: приглушённые; первые четыре — для новых проектов по умолчанию
FOLDER_COLORS = ["#5b9bd5", "#9a9ca3", "#4fae9b", "#d2a24c", "#6dbb6a", "#d16969", "#a993c4"]
DEFAULT_FOLDER_COLORS = FOLDER_COLORS[:4]

QSS = f"""
QWidget {{ color: {TEXT}; font-size: 10pt; }}
QMainWindow, QDialog, #page {{ background: {BG}; }}
QToolTip {{ background: {CARD}; color: {TEXT}; border: 1px solid {BORDER_STRONG}; padding: 4px 6px; }}

#sidebar {{ background: {SIDEBAR}; border-right: 1px solid {BORDER}; }}
#sidebar QLabel {{ background: transparent; }}
#navButton {{ text-align: left; padding: 9px 14px; border-radius: 6px; border: none;
              background: transparent; font-size: 10.5pt; color: #c8c8cc; }}
#navButton:hover {{ background: #232325; }}
#navButton:checked {{ background: {SELECTED}; color: #ffffff; font-weight: 600; }}
#separator {{ background: {BORDER}; max-height: 1px; min-height: 1px; }}
#muted {{ color: {MUTED}; background: transparent; }}
#error {{ color: {RED}; background: transparent; }}
#title {{ font-size: 13pt; font-weight: 600; background: transparent; }}
#bigTitle {{ font-size: 15pt; font-weight: 600; background: transparent; }}
#dialogTitle {{ font-size: 12pt; font-weight: 600; background: transparent; }}
#fieldLabel {{ color: {MUTED}; font-size: 9pt; background: transparent; }}
#banner {{ background: rgba(215,165,66,0.12); border: 1px solid rgba(215,165,66,0.35);
           border-radius: 6px; padding: 8px 10px; }}

#brandPanel {{ background: {SIDEBAR}; border-right: 1px solid {BORDER}; }}
#brandPanel QLabel {{ background: transparent; }}
#brandName {{ font-size: 20pt; font-weight: 700; }}

QPushButton {{ background: {CARD}; border: 1px solid {BORDER_STRONG}; border-radius: 6px;
               padding: 7px 14px; }}
QPushButton:hover {{ background: {CARD_HOVER}; border-color: #55555b; }}
QPushButton:pressed {{ background: {SELECTED}; }}
QPushButton:focus {{ border-color: {ACCENT}; }}
QPushButton:disabled {{ color: {DISABLED}; border-color: {BORDER}; }}
QPushButton#accent {{ background: {ACCENT}; border: 1px solid {ACCENT}; color: white; font-weight: 600; }}
QPushButton#accent:hover {{ background: {ACCENT_HOVER}; border-color: {ACCENT_HOVER}; }}
QPushButton#accent:disabled {{ background: #20456b; border-color: #20456b; color: #9fb4c9; }}
QPushButton#danger {{ background: #b33c3c; border: 1px solid #b33c3c; color: white; font-weight: 600; }}
QPushButton#danger:hover {{ background: #c84848; border-color: #c84848; }}
QPushButton#big {{ padding: 10px 16px; font-size: 10.5pt; }}
QPushButton#flat, QToolButton#flat {{ background: transparent; border: none; padding: 6px 8px; }}
QPushButton#flat:hover, QToolButton#flat:hover {{ background: #2a2a2c; border-radius: 6px; }}
QPushButton#link {{ background: transparent; border: none; color: {LINK}; padding: 2px; text-align: left; }}
QPushButton#link:hover {{ text-decoration: underline; }}
QPushButton#subtleLink {{ background: transparent; border: none; color: {MUTED}; padding: 2px; font-size: 8.5pt; }}
QPushButton#subtleLink:hover {{ color: {TEXT}; text-decoration: underline; }}

QToolButton {{ background: {CARD}; border: 1px solid {BORDER_STRONG}; border-radius: 6px; padding: 6px 8px; }}
QToolButton:hover {{ background: {CARD_HOVER}; }}
QToolButton:checked {{ background: {SELECTED}; border-color: #5a5a60; }}
QToolButton::menu-indicator {{ image: none; width: 0px; }}

QLineEdit, QPlainTextEdit, QTextEdit {{ background: {INPUT}; border: 1px solid {BORDER_STRONG}; border-radius: 6px;
               padding: 6px 10px; selection-background-color: #264f78; }}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus {{ border-color: {ACCENT}; }}
QLineEdit:disabled {{ color: {DISABLED}; }}
QLineEdit#search {{ border-radius: 6px; padding: 7px 12px; }}
QLineEdit#big {{ padding: 9px 12px; font-size: 11pt; }}

QComboBox {{ background: {CARD}; border: 1px solid {BORDER_STRONG}; border-radius: 6px; padding: 6px 10px; }}
QComboBox:hover {{ background: {CARD_HOVER}; }}
QComboBox:focus {{ border-color: {ACCENT}; }}
QComboBox::drop-down {{ border: none; width: 20px; }}
QComboBox QAbstractItemView {{ background: {CARD}; border: 1px solid {BORDER_STRONG}; outline: none;
                               selection-background-color: {SELECTED}; }}

QMenu {{ background: {CARD}; border: 1px solid {BORDER_STRONG}; border-radius: 6px; padding: 4px; }}
QMenu::item {{ padding: 7px 22px 7px 14px; border-radius: 4px; }}
QMenu::item:selected {{ background: {ACCENT}; color: white; }}
QMenu::item:disabled {{ color: {DISABLED}; }}
QMenu::separator {{ height: 1px; background: {BORDER}; margin: 4px 8px; }}

QListView, QTreeView, QListWidget, QTreeWidget {{ background: transparent; border: none; outline: none; }}
QListWidget#panel, QTreeWidget#panel {{ background: {SIDEBAR}; border: 1px solid {BORDER}; border-radius: 6px; padding: 4px; }}
QTreeView::item, QListWidget::item, QTreeWidget::item {{ padding: 4px; border-radius: 4px; }}
QTreeView::item:hover, QListWidget::item:hover, QTreeWidget::item:hover {{ background: #2a2a2c; }}
QTreeView::item:selected, QListWidget::item:selected, QTreeWidget::item:selected {{ background: {SELECTED}; color: #ffffff; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{ background: transparent; color: {MUTED}; border: none; border-bottom: 1px solid {BORDER};
                        padding: 6px; }}

QScrollArea {{ background: transparent; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle {{ background: #3e3e42; border-radius: 4px; min-height: 30px; min-width: 30px; }}
QScrollBar::handle:hover {{ background: #4f4f55; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: none; border: none; }}

QTabWidget::pane {{ border: none; border-top: 1px solid {BORDER}; }}
QTabBar {{ background: transparent; }}
QTabBar::tab {{ background: transparent; padding: 8px 16px; color: {MUTED}; border: none;
                border-bottom: 2px solid transparent; }}
QTabBar::tab:hover {{ color: {TEXT}; }}
QTabBar::tab:selected {{ color: #ffffff; border-bottom: 2px solid {ACCENT}; }}
QSplitter::handle {{ background: {BORDER}; }}
QSplitter::handle:horizontal {{ width: 1px; }}
QCheckBox {{ background: transparent; spacing: 8px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid #55555b; border-radius: 4px; background: {INPUT}; }}
QCheckBox::indicator:hover {{ border-color: {ACCENT}; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; image: url(:/qt-project.org/styles/commonstyle/images/checkbox_checked.png); }}
QProgressBar {{ background: #2a2a2c; border: none; border-radius: 3px; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 3px; }}
QStatusBar {{ background: {BG}; color: {MUTED}; border-top: 1px solid {BORDER}; }}
QStatusBar QLabel {{ color: {MUTED}; }}
"""


# ---- тёмный заголовок окна Windows ----------------------------------------------------------

def _colorref(hex_color: str) -> int:
    c = QColor(hex_color)
    return c.red() | (c.green() << 8) | (c.blue() << 16)


def dark_titlebar(widget, caption: str = BG) -> None:
    """Тёмная рамка и заголовок окна (Windows 10 20H1+ / Windows 11). На других системах — ничего."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        hwnd = ctypes.c_void_p(int(widget.winId()))
        dwm = ctypes.windll.dwmapi
        on = ctypes.c_int(1)
        if dwm.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(on), 4) != 0:  # DWMWA_USE_IMMERSIVE_DARK_MODE
            dwm.DwmSetWindowAttribute(hwnd, 19, ctypes.byref(on), 4)      # то же на старых сборках
        cap = ctypes.c_int(_colorref(caption))
        dwm.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(cap), 4)          # DWMWA_CAPTION_COLOR (Win 11)
        border = ctypes.c_int(_colorref(BORDER))
        dwm.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(border), 4)       # DWMWA_BORDER_COLOR (Win 11)
    except Exception:  # noqa: BLE001 — косметика, не должна ломать запуск
        pass


class _WindowFilter(QObject):
    """Красит заголовок каждого нового окна или диалога при первом показе."""

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Show and obj.isWidgetType() and obj.isWindow() \
                and obj.windowType() in (Qt.Window, Qt.Dialog) and not obj.property("_tgvc_dark"):
            obj.setProperty("_tgvc_dark", True)
            dark_titlebar(obj)
        return False


def apply(app: QApplication) -> None:
    app.setStyle("Fusion")
    p = QPalette()
    for role, color in {
        QPalette.Window: BG, QPalette.WindowText: TEXT, QPalette.Base: INPUT,
        QPalette.AlternateBase: CARD, QPalette.Text: TEXT, QPalette.Button: CARD,
        QPalette.ButtonText: TEXT, QPalette.Highlight: ACCENT, QPalette.HighlightedText: "#ffffff",
        QPalette.ToolTipBase: CARD, QPalette.ToolTipText: TEXT, QPalette.PlaceholderText: "#727277",
        QPalette.Link: LINK, QPalette.Mid: BORDER, QPalette.Dark: "#121212", QPalette.Light: "#3a3a3e",
    }.items():
        p.setColor(role, QColor(color))
    for role in (QPalette.Text, QPalette.ButtonText, QPalette.WindowText):
        p.setColor(QPalette.Disabled, role, QColor(DISABLED))
    app.setPalette(p)
    app.setStyleSheet(QSS)
    app._tgvc_window_filter = _WindowFilter(app)
    app.installEventFilter(app._tgvc_window_filter)
