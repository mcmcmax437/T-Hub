"""Языки интерфейса: английский, русский, украинский, польский.

Исходные тексты в коде — русские, они же ключи словарей переводов (tgvc/locales/*.py).
Язык выбирается один раз при импорте (настройка «language» в config.json, по умолчанию —
язык Windows); в главном окне смена языка применяется после перезапуска, как и смена темы,
а окно входа перестраивается сразу (set_language).

    tr("Ветка {name} удалена", name=b)       — перевод с подстановкой
    plural(3, "файл|файла|файлов")          — «3 файла» / «3 files» / «3 pliki»
    tr_msg(str(e))                          — перевод готового сообщения ядра по шаблонам
"""

import locale
import re
import sys

from . import config
from .locales import en, pl, uk

LANGS = {"en": "English", "ru": "Русский", "uk": "Українська", "pl": "Polski"}
_TABLES = {"en": en.T, "uk": uk.T, "pl": pl.T, "ru": {}}
_WIN_LANG = {0x09: "en", 0x19: "ru", 0x22: "uk", 0x15: "pl"}  # основной LANGID Windows


def system_language() -> str:
    code = None
    if sys.platform == "win32":
        try:
            import ctypes
            code = _WIN_LANG.get(ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF)
        except Exception:  # noqa: BLE001
            code = None
    if not code:
        try:
            loc = (locale.getlocale()[0] or "").lower()
        except Exception:  # noqa: BLE001
            loc = ""
        code = next((k for k in LANGS if loc.startswith(k)), None)
        if not code and loc.startswith(("russian", "ukrainian", "polish")):
            code = {"r": "ru", "u": "uk", "p": "pl"}[loc[0]]
    return code or "en"


def resolve(choice: str | None = None) -> str:
    """system | en | ru | uk | pl → en | ru | uk | pl."""
    if choice is None:
        try:
            choice = config.load_config().get("language", "system")
        except Exception:  # noqa: BLE001
            choice = "system"
    return choice if choice in LANGS else system_language()


current = resolve()
_table: dict = _TABLES[current]
_reverse: dict | None = None
_templates: list | None = None


def set_language(choice: str | None = None) -> None:
    """Сменить язык на лету. Действует на тексты, созданные после вызова (окно входа пересоздаётся)."""
    global current, _table, _reverse, _templates
    current = resolve(choice)
    _table = _TABLES[current]
    _reverse = None
    _templates = None


def tr(src: str, /, **kw) -> str:
    s = _table.get(src, src)
    return s.format(**kw) if kw else s


def source_of(text: str) -> str:
    """Исходный (русский) текст по переводу — чтобы узнавать заголовки окон на любом языке."""
    global _reverse
    if _reverse is None:
        _reverse = {v: k for k, v in _table.items()}
    return _reverse.get(text, text)


def _plural_index(n: int) -> int:
    n = abs(int(n))
    if current == "en":
        return 0 if n == 1 else 1
    n10, n100 = n % 10, n % 100
    if current == "pl":
        return 0 if n == 1 else 1 if 2 <= n10 <= 4 and not 12 <= n100 <= 14 else 2
    return 0 if n10 == 1 and n100 != 11 else 1 if 2 <= n10 <= 4 and not 12 <= n100 <= 14 else 2


def plural(n: int, forms: str) -> str:
    words = tr(forms).split("|")
    return f"{n} {words[min(_plural_index(n), len(words) - 1)]}"


def tr_msg(text: str) -> str:
    """Переводит сообщение, уже собранное ядром (например «Ветка main уже существует.»)."""
    global _templates
    if not text or not _table:
        return text
    if text in _table:
        return _table[text]
    if _templates is None:
        _templates = []
        for key, val in _table.items():
            if "{" not in key:
                continue
            names = re.findall(r"\{(\w+)\}", key)
            if not names or len(set(names)) != len(names):
                continue
            pattern = re.escape(key)
            for name in names:
                pattern = pattern.replace(re.escape("{" + name + "}"), f"(?P<{name}>.+?)", 1)
            literal = len(re.sub(r"\{\w+\}", "", key))
            _templates.append((literal, re.compile("^" + pattern + "$", re.S), val))
        # сначала самые конкретные шаблоны: «Ветки {name} в Telegram нет.» раньше «Ветки {name} нет.»
        _templates.sort(key=lambda t: -t[0])
        _templates = [(rx, val) for _, rx, val in _templates]
    for rx, val in _templates:
        m = rx.match(text)
        if m:
            try:
                return val.format(**m.groupdict())
            except (KeyError, IndexError):
                return text
    return text
