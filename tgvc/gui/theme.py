"""Тёмная тема в духе IDE (нейтральный серый, белый текст, один синий акцент): палитра Qt + таблица стилей."""

import sys

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

DARK = {
    "BG": "#1e1e1e", "SIDEBAR": "#181818", "CARD": "#252526", "CARD_HOVER": "#2d2d2f", "SELECTED": "#37373d",
    "BORDER": "#333336", "BORDER_STRONG": "#45454a", "BORDER_HOVER": "#55555b", "INPUT": "#2a2a2c",
    "PREVIEW": "#1b1b1c", "HOVER": "#2a2a2c", "NAV_TEXT": "#c8c8cc", "NAV_HOVER": "#232325",
    "STRONG": "#ffffff", "TEXT": "#e4e4e4", "MUTED": "#8f8f94", "DISABLED": "#5c5c62",
    "PLACEHOLDER": "#727277", "TEXT_SELECTION": "#264f78", "SCROLL": "#3e3e42", "SCROLL_HOVER": "#4f4f55",
    "ACCENT": "#0a74da", "ACCENT_HOVER": "#1d84e6", "ACCENT_OFF_BG": "#20456b", "ACCENT_OFF_FG": "#9fb4c9",
    "DANGER": "#b33c3c", "DANGER_HOVER": "#c84848", "LINK": "#4daafc",
    "GREEN": "#4ec27a", "YELLOW": "#d7a542", "RED": "#e06060", "STAR": "#e2c08d",
    "FILE_SHEET": "#2e2e31", "FILE_FOLD": "#404044", "FILE_LINES": "#56565c",
    "SHADOW": "#121212", "BEVEL": "#3a3a3e", "DIFF_BG": "#181818",
}

LIGHT = {
    "BG": "#f7f8fa", "SIDEBAR": "#eef0f3", "CARD": "#ffffff", "CARD_HOVER": "#f3f5f8", "SELECTED": "#dce4f2",
    "BORDER": "#dfe1e5", "BORDER_STRONG": "#c9ccd2", "BORDER_HOVER": "#aeb2b9", "INPUT": "#ffffff",
    "PREVIEW": "#f0f2f5", "HOVER": "#e9ecf0", "NAV_TEXT": "#3b3f46", "NAV_HOVER": "#e3e6ea",
    "STRONG": "#000000", "TEXT": "#1f2328", "MUTED": "#6c707e", "DISABLED": "#a8adb5",
    "PLACEHOLDER": "#9a9ea6", "TEXT_SELECTION": "#b3d1f5", "SCROLL": "#c9ccd2", "SCROLL_HOVER": "#aeb2b9",
    "ACCENT": "#3574f0", "ACCENT_HOVER": "#2f66d6", "ACCENT_OFF_BG": "#a9c2f2", "ACCENT_OFF_FG": "#eef3fd",
    "DANGER": "#d1393f", "DANGER_HOVER": "#b92f35", "LINK": "#2a6fd6",
    "GREEN": "#1f8a3c", "YELLOW": "#a86f00", "RED": "#d1393f", "STAR": "#d39a12",
    "FILE_SHEET": "#e6e8ec", "FILE_FOLD": "#cfd2d8", "FILE_LINES": "#b4b8bf",
    "SHADOW": "#c9ccd2", "BEVEL": "#ffffff", "DIFF_BG": "#ffffff",
}

THEMES = ("system", "dark", "light")
current = "dark"  # фактически применённая тема: dark | light


def _use(pal: dict) -> None:
    globals().update(pal)


_use(DARK)

# цвета папок проектов: приглушённые; первые четыре — для новых проектов по умолчанию
FOLDER_COLORS = ["#5b9bd5", "#9a9ca3", "#4fae9b", "#d2a24c", "#6dbb6a", "#d16969", "#a993c4"]
DEFAULT_FOLDER_COLORS = FOLDER_COLORS[:4]

def _shade(color: str, factor: int) -> str:
    """Темнее (factor > 100) или светлее (< 100) — для состояния «нажато»."""
    c = QColor(color)
    return (c.darker(factor) if factor >= 100 else c.lighter(200 - factor)).name()


def build_qss() -> str:
    pressed = _shade(SELECTED, 112 if current == "light" else 88)
    accent_pressed = _shade(ACCENT, 125)
    danger_pressed = _shade(DANGER, 125)
    return f"""
QWidget {{ color: {TEXT}; font-size: 10pt; }}
QMainWindow, QDialog, #page {{ background: {BG}; }}
QToolTip {{ background: {CARD}; color: {TEXT}; border: 1px solid {BORDER_STRONG}; padding: 4px 6px; }}

#sidebar {{ background: {SIDEBAR}; border-right: 1px solid {BORDER}; }}
#sidebar QLabel {{ background: transparent; }}
#navButton {{ text-align: left; padding: 9px 14px; border-radius: 6px; border: none;
              background: transparent; font-size: 10.5pt; color: {NAV_TEXT}; }}
#navButton:hover {{ background: {NAV_HOVER}; }}
#navButton:pressed {{ background: {pressed}; padding-top: 10px; padding-bottom: 8px; }}
#navButton:checked {{ background: {SELECTED}; color: {STRONG}; font-weight: 600; }}
#separator {{ background: {BORDER}; max-height: 1px; min-height: 1px; }}
#muted {{ color: {MUTED}; background: transparent; }}
#error {{ color: {RED}; background: transparent; }}
#title {{ font-size: 13pt; font-weight: 600; background: transparent; }}
#bigTitle {{ font-size: 15pt; font-weight: 600; background: transparent; }}
#dialogTitle {{ font-size: 12pt; font-weight: 600; background: transparent; }}
#fieldLabel {{ color: {MUTED}; font-size: 9pt; background: transparent; }}
#banner {{ background: rgba(215,165,66,0.12); border: 1px solid rgba(215,165,66,0.35);
           border-radius: 6px; padding: 8px 10px; }}

#changesBar {{ background: rgba(215,165,66,0.10); border: 1px solid rgba(215,165,66,0.45); border-radius: 8px; }}
#changesBar QLabel {{ background: transparent; }}
#uploadBox {{ background: transparent; border-radius: 8px; }}
#uploadBox[clickable="true"]:hover {{ background: {HOVER}; }}
#uploadBox QLabel {{ background: transparent; }}
#queueLink {{ color: {LINK}; background: transparent; }}
#uploadQueue {{ background: {CARD}; border: 1px solid {BORDER_STRONG}; border-radius: 10px; }}
#uploadQueue QLabel {{ background: transparent; }}
#queueList {{ background: {BG}; border: 1px solid {BORDER}; border-radius: 8px; }}
#adBanner {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 10px; }}
#adBanner:hover {{ border-color: {BORDER_STRONG}; }}
#adBanner QLabel {{ background: transparent; }}
#adTag {{ color: {MUTED}; font-size: 7.5pt; border: 1px solid {BORDER}; border-radius: 4px; padding: 0 4px; }}
#proBadge {{ color: #ffffff; background: {ACCENT}; font-size: 8pt; font-weight: 600; border-radius: 4px; padding: 1px 6px; }}
#settingsCard {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 10px; }}
#settingsCard QLabel {{ background: transparent; }}
QToolButton#themeToggle {{ background: transparent; border: 1px solid {BORDER}; border-radius: 15px; padding: 0px; }}
QToolButton#themeToggle:hover {{ background: {HOVER}; border-color: {BORDER_HOVER}; }}
QToolButton#themeToggle:pressed {{ background: {pressed}; }}
#iconTile {{ background: {HOVER}; border: 1px solid {BORDER}; border-radius: 19px; }}
#cardTitle {{ font-size: 11pt; font-weight: 600; }}
#insetBox {{ background: {BG}; border: 1px solid {BORDER}; border-radius: 8px; }}
#insetBox QLabel {{ background: transparent; }}
#segment {{ background: {BG}; border: 1px solid {BORDER}; border-radius: 8px; }}
QPushButton#segmentButton {{ background: transparent; border: 1px solid transparent; border-radius: 6px;
                             padding: 6px 16px; color: {MUTED}; }}
QPushButton#segmentButton:hover {{ color: {TEXT}; }}
QPushButton#segmentButton:pressed {{ background: {pressed}; }}
QPushButton#segmentButton:checked {{ background: {CARD_HOVER}; border-color: {ACCENT}; color: {STRONG}; font-weight: 600; }}
QPushButton#listLink {{ background: transparent; border: none; text-align: left; padding: 10px 0px; }}
QPushButton#listLink:hover {{ color: {LINK}; }}
QPushButton#listLink:pressed {{ color: {ACCENT}; padding: 11px 0px 9px 2px; }}
QPushButton#dangerLink {{ background: transparent; border: none; color: {RED}; padding: 2px 0px; }}
QPushButton#dangerLink:hover {{ text-decoration: underline; }}
QPushButton#dangerOutline {{ background: transparent; border: 1px solid {BORDER_STRONG}; color: {RED}; }}
QPushButton#dangerOutline:hover {{ border-color: {RED}; }}
QPushButton#dangerOutline:pressed {{ background: rgba(224,96,96,0.14); border-color: {RED}; }}

#brandPanel {{ background: {SIDEBAR}; border-right: 1px solid {BORDER}; }}
#brandPanel QLabel {{ background: transparent; }}
#brandName {{ font-size: 20pt; font-weight: 700; }}

QPushButton {{ background: {CARD}; border: 1px solid {BORDER_STRONG}; border-radius: 6px;
               padding: 7px 14px; }}
QPushButton:hover {{ background: {CARD_HOVER}; border-color: {BORDER_HOVER}; }}
QPushButton:pressed {{ background: {pressed}; border-color: {BORDER_HOVER}; padding: 8px 14px 6px 14px; }}
QPushButton:focus {{ border-color: {ACCENT}; }}
QPushButton:disabled {{ color: {DISABLED}; border-color: {BORDER}; }}
QPushButton#accent {{ background: {ACCENT}; border: 1px solid {ACCENT}; color: white; font-weight: 600; }}
QPushButton#accent:hover {{ background: {ACCENT_HOVER}; border-color: {ACCENT_HOVER}; }}
QPushButton#accent:pressed {{ background: {accent_pressed}; border-color: {accent_pressed}; }}
QPushButton#accent:disabled {{ background: {ACCENT_OFF_BG}; border-color: {ACCENT_OFF_BG}; color: {ACCENT_OFF_FG}; }}
QPushButton#danger {{ background: {DANGER}; border: 1px solid {DANGER}; color: white; font-weight: 600; }}
QPushButton#danger:hover {{ background: {DANGER_HOVER}; border-color: {DANGER_HOVER}; }}
QPushButton#danger:pressed {{ background: {danger_pressed}; border-color: {danger_pressed}; }}
QPushButton#big {{ padding: 10px 16px; font-size: 10.5pt; }}
QPushButton#flat, QToolButton#flat {{ background: transparent; border: none; padding: 6px 8px; }}
QPushButton#flat:hover, QToolButton#flat:hover {{ background: {HOVER}; border-radius: 6px; }}
QPushButton#flat:pressed, QToolButton#flat:pressed {{ background: {pressed}; border-radius: 6px; }}
QPushButton#link {{ background: transparent; border: none; color: {LINK}; padding: 2px; text-align: left; }}
QPushButton#link:hover {{ text-decoration: underline; }}
QPushButton#subtleLink {{ background: transparent; border: none; color: {MUTED}; padding: 2px; font-size: 8.5pt; }}
QPushButton#subtleLink:hover {{ color: {TEXT}; text-decoration: underline; }}

QToolButton {{ background: {CARD}; border: 1px solid {BORDER_STRONG}; border-radius: 6px; padding: 6px 8px; }}
QToolButton:hover {{ background: {CARD_HOVER}; }}
QToolButton:pressed {{ background: {pressed}; border-color: {BORDER_HOVER}; padding: 7px 8px 5px 8px; }}
QToolButton:checked {{ background: {SELECTED}; border-color: {BORDER_HOVER}; }}
QToolButton::menu-indicator {{ image: none; width: 0px; }}
QToolButton#navArrow {{ background: transparent; border: none; border-radius: 15px; padding: 5px; }}
QToolButton#navArrow:hover {{ background: {HOVER}; }}
QToolButton#navArrow:pressed {{ background: {pressed}; padding: 6px 5px 4px 5px; }}
QToolButton#viewChip {{ background: transparent; border: 1px solid transparent; border-radius: 7px; padding: 4px 8px; color: {MUTED}; }}
QToolButton#viewChip:hover {{ background: {HOVER}; color: {TEXT}; }}
QToolButton#viewChip:pressed, QToolButton#viewChip:open {{ background: {pressed}; }}
QToolButton#viewChip[active="true"] {{ background: {SELECTED}; border-color: {ACCENT}; color: {STRONG}; }}
QFrame#pathBar {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 8px; }}
QFrame#pathBar:hover {{ border-color: {BORDER_STRONG}; }}
QPushButton#pathSeg {{ background: transparent; border: none; border-radius: 5px; padding: 4px 7px; color: {MUTED}; }}
QPushButton#pathSeg:hover {{ background: {HOVER}; color: {TEXT}; }}
QPushButton#pathSeg:pressed {{ background: {pressed}; }}
QPushButton#pathSegLast {{ background: transparent; border: none; border-radius: 5px; padding: 4px 7px; font-weight: 600; color: {TEXT}; }}
QToolButton#pathChevron {{ background: transparent; border: none; border-radius: 5px; padding: 2px; }}
QToolButton#pathChevron:hover {{ background: {HOVER}; }}
QToolButton#pathChevron:pressed, QToolButton#pathChevron:open {{ background: {pressed}; }}

QLineEdit, QPlainTextEdit, QTextEdit {{ background: {INPUT}; border: 1px solid {BORDER_STRONG}; border-radius: 6px;
               padding: 6px 10px; selection-background-color: {TEXT_SELECTION}; }}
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
QTreeView::item:hover, QListWidget::item:hover, QTreeWidget::item:hover {{ background: {HOVER}; }}
QTreeView::item:selected, QListWidget::item:selected, QTreeWidget::item:selected {{ background: {SELECTED}; color: {STRONG}; }}
QTreeWidget#folderTree {{ background: transparent; border: none; show-decoration-selected: 0; }}
QTreeWidget#folderTree::item {{ padding: 3px 2px; }}
QTreeWidget#folderTree::item:hover, QTreeWidget#folderTree::item:selected {{ background: transparent; color: {STRONG}; }}
QLabel#sectionTitle {{ color: {MUTED}; font-size: 8pt; font-weight: 600; letter-spacing: 0.5px; padding-left: 4px; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{ background: transparent; color: {MUTED}; border: none; border-bottom: 1px solid {BORDER};
                        padding: 6px; }}

QScrollArea {{ background: transparent; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle {{ background: {SCROLL}; border-radius: 4px; min-height: 30px; min-width: 30px; }}
QScrollBar::handle:hover {{ background: {SCROLL_HOVER}; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: none; border: none; }}

QTabWidget::pane {{ border: none; border-top: 1px solid {BORDER}; }}
QTabBar {{ background: transparent; }}
QTabBar::tab {{ background: transparent; padding: 8px 16px; color: {MUTED}; border: none;
                border-bottom: 2px solid transparent; }}
QTabBar::tab:hover {{ color: {TEXT}; }}
QTabBar::tab:selected {{ color: {STRONG}; border-bottom: 2px solid {ACCENT}; }}
QSplitter::handle {{ background: {BORDER}; }}
QSplitter::handle:horizontal {{ width: 1px; }}
QCheckBox {{ background: transparent; spacing: 8px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid {BORDER_HOVER}; border-radius: 4px; background: {INPUT}; }}
QCheckBox::indicator:hover {{ border-color: {ACCENT}; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; image: url(:/qt-project.org/styles/commonstyle/images/checkbox_checked.png); }}
QProgressBar {{ background: {HOVER}; border: none; border-radius: 3px; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 3px; }}
QStatusBar {{ background: {BG}; color: {MUTED}; border-top: 1px solid {BORDER}; }}
QStatusBar QLabel {{ color: {MUTED}; }}
"""


# ---- тёмный заголовок окна Windows ----------------------------------------------------------

def _colorref(hex_color: str) -> int:
    c = QColor(hex_color)
    return c.red() | (c.green() << 8) | (c.blue() << 16)


def dark_titlebar(widget) -> None:
    """Тёмная рамка и заголовок окна (Windows 10 20H1+ / Windows 11). На других системах — ничего."""
    if sys.platform != "win32":
        return
    dark = current == "dark"
    caption = BG
    try:
        import ctypes
        hwnd = ctypes.c_void_p(int(widget.winId()))
        dwm = ctypes.windll.dwmapi
        on = ctypes.c_int(1 if dark else 0)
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


def system_is_light() -> bool:
    """Светлая ли тема приложений в Windows (без QApplication — чтобы работать до импорта окон)."""
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
                return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 1
        except OSError:
            return False
    app = QApplication.instance()
    try:
        return bool(app) and app.styleHints().colorScheme() == Qt.ColorScheme.Light
    except AttributeError:
        return False


def resolve(choice: str | None = None) -> str:
    """system | dark | light → dark | light."""
    if choice is None:
        from .. import config
        choice = config.load_config().get("theme", "system")
    if choice in ("dark", "light"):
        return choice
    return "light" if system_is_light() else "dark"


def apply(app: QApplication, choice: str | None = None) -> None:
    global current
    current = resolve(choice)
    _use(LIGHT if current == "light" else DARK)
    if app.style().name().lower() != "fusion":  # повторная установка стиля перекрашивает всё — только раз
        app.setStyle("Fusion")
    p = QPalette()
    for role, color in {
        QPalette.Window: BG, QPalette.WindowText: TEXT, QPalette.Base: INPUT,
        QPalette.AlternateBase: CARD, QPalette.Text: TEXT, QPalette.Button: CARD,
        QPalette.ButtonText: TEXT, QPalette.Highlight: ACCENT, QPalette.HighlightedText: "#ffffff",
        QPalette.ToolTipBase: CARD, QPalette.ToolTipText: TEXT, QPalette.PlaceholderText: PLACEHOLDER,
        QPalette.Link: LINK, QPalette.Mid: BORDER, QPalette.Dark: SHADOW, QPalette.Light: BEVEL,
    }.items():
        p.setColor(role, QColor(color))
    for role in (QPalette.Text, QPalette.ButtonText, QPalette.WindowText):
        p.setColor(QPalette.Disabled, role, QColor(DISABLED))
    app.setPalette(p)
    app.setStyleSheet(build_qss())
    if not hasattr(app, "_tgvc_window_filter"):
        app._tgvc_window_filter = _WindowFilter(app)
        app.installEventFilter(app._tgvc_window_filter)
        from .effects import PressEffects  # волна при нажатии на любую кнопку
        app._tgvc_press = PressEffects(app)
        app.installEventFilter(app._tgvc_press)


# палитра выбирается уже при импорте: модули окон берут цвета из theme на этапе импорта
current = resolve()
_use(LIGHT if current == "light" else DARK)
