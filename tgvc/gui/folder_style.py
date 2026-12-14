"""Оформление папок на этом компьютере: цвет и значок.

Хранится в config.json по полному пути папки и в Telegram не отправляется —
это личная настройка вида, как цвет папки проекта.
"""

import os

from PySide6.QtCore import QSize, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QGridLayout, QLabel, QMenu, QToolButton, QVBoxLayout, QWidget, QWidgetAction

from .. import config
from ..i18n import tr
from . import dialogs, theme
from .painting import EMBLEM_EMOJI, EMBLEM_ICONS, emblem_glyph, icon

KEY = "folder_styles"


def _key(path) -> str:
    return os.path.normcase(os.path.abspath(str(path)))


def get(path) -> dict:
    return dict((config.load_config().get(KEY) or {}).get(_key(path)) or {})


def emblem(path) -> str | None:
    return get(path).get("emblem")


def color(path, default: str) -> str:
    return get(path).get("color") or default


def update(path, **values) -> None:
    """Задать цвет/значок; значение None убирает его."""
    cfg = config.load_config()
    styles = cfg.setdefault(KEY, {})
    st = dict(styles.get(_key(path)) or {})
    for k, v in values.items():
        if v:
            st[k] = v
        else:
            st.pop(k, None)
    if st:
        styles[_key(path)] = st
    else:
        styles.pop(_key(path), None)
    config.save_config(cfg)


def move(old, new) -> None:
    """Папку переименовали — её оформление (и вложенных папок) переезжает вместе с ней."""
    cfg = config.load_config()
    styles = cfg.get(KEY) or {}
    o, n = _key(old), _key(new)
    moved = {}
    for k, v in styles.items():
        if k == o or k.startswith(o + os.sep):
            moved[n + k[len(o):]] = v
        else:
            moved[k] = v
    if moved != styles:
        cfg[KEY] = moved
        config.save_config(cfg)


def _close_chain(menu: QMenu) -> None:
    w = menu
    while isinstance(w, QMenu):
        w.close()
        w = w.parentWidget()


def add_menus(menu: QMenu, parent, current_color: str, current_emblem: str | None, on_color, on_emblem) -> None:
    """Подменю «Цвет папки» и «Значок папки». on_color(c) / on_emblem(e|None) вызываются после закрытия меню."""
    colors = menu.addMenu(icon("palette", theme.TEXT, 16), tr("Цвет папки"))
    for c in theme.FOLDER_COLORS:
        a = colors.addAction(icon("folder", c, 16), "", lambda c=c: on_color(c))
        a.setIconVisibleInMenu(True)
        a.setCheckable(True)
        a.setChecked(c.lower() == (current_color or "").lower())

    em = menu.addMenu(icon("star", theme.TEXT, 16), tr("Значок папки"))
    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(8, 6, 8, 6)
    lay.setSpacing(4)

    def pick(value):
        _close_chain(em)
        QTimer.singleShot(0, lambda: on_emblem(value))

    def grid(title: str, values, prefix: str):
        t = QLabel(title)
        t.setObjectName("muted")
        lay.addWidget(t)
        g = QGridLayout()
        g.setSpacing(2)
        for i, v in enumerate(values):
            value = f"{prefix}:{v}"
            b = QToolButton()
            b.setAutoRaise(True)
            b.setCheckable(True)
            b.setChecked(value == current_emblem)
            b.setIcon(QIcon(emblem_glyph(value, 22)))
            b.setIconSize(QSize(22, 22))
            b.setFixedSize(36, 34)
            b.clicked.connect(lambda _=False, value=value: pick(value))
            g.addWidget(b, i // 8, i % 8)
        lay.addLayout(g)

    grid(tr("Значки"), EMBLEM_ICONS, "icon")
    grid(tr("Эмодзи"), EMBLEM_EMOJI, "emoji")
    wa = QWidgetAction(em)
    wa.setDefaultWidget(box)
    em.addAction(wa)
    em.addSeparator()

    def custom():
        text, ok = dialogs.get_text(parent, tr("Значок папки"),
                                    tr("Вставьте эмодзи или символ (Win + . — панель эмодзи):"))
        text = text.strip()
        if ok and text:
            on_emblem("emoji:" + text[:8])

    em.addAction(tr("Свой эмодзи…"), custom)
    a = em.addAction(tr("Без значка"), lambda: on_emblem(None))
    a.setEnabled(bool(current_emblem))
