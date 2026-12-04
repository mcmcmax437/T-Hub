"""Сквозной тест TGVC на локальном бэкенде (имитация «Избранного» в папке).

Запуск:  .venv\\Scripts\\python.exe tests\\test_e2e.py
"""

import os
import shutil
import sys
import tempfile
from pathlib import Path

BASE = Path(tempfile.mkdtemp(prefix="tgvc-test-"))
os.environ["TGVC_HOME"] = str(BASE / "home")
os.environ["TGVC_REMOTE"] = "local:" + str(BASE / "saved")
os.environ["TGVC_PASSWORD"] = "correct horse battery"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tgvc.cli import main  # noqa: E402


def run(cwd, *args, expect=0):
    old = os.getcwd()
    os.chdir(cwd)
    try:
        print(f"\n$ ({Path(cwd).name}) tgvc {' '.join(args)}")
        code = main(list(args))
    finally:
        os.chdir(old)
    assert code == expect, f"tgvc {args} вернул {code}, ожидалось {expect}"


def files(root: Path) -> dict:
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for p in root.rglob("*") if p.is_file() and ".tgvc" not in p.parts}


def saved_messages():
    import json
    return json.loads((BASE / "saved" / "messages.json").read_text("utf-8"))["messages"]


def main_test():
    a, b, c = BASE / "a", BASE / "b", BASE / "c"
    a.mkdir()

    run(BASE, "login")

    # 1. Создание проекта и первый push
    (a / "README.md").write_text("# Проект\nстрока 2\nстрока 3\nстрока 4\nстрока 5\n", "utf-8")
    (a / "src" / "app").mkdir(parents=True)
    (a / "src" / "app" / "main.py").write_text("print('hello')\n", "utf-8")
    (a / "assets").mkdir()
    big = bytearray(os.urandom(40 * 1024 * 1024))  # 40 МБ → несколько кусков FastCDC (1–16 МБ)
    (a / "assets" / "video.bin").write_bytes(big)
    (a / "assets" / "logo.png").write_bytes(b"\x89PNG\0\0binary")
    (a / "node_modules").mkdir()
    (a / "node_modules" / "junk.js").write_text("x", "utf-8")
    run(a, "init", "--name", "demo")
    (a / ".tgvcignore").write_text("node_modules/\n", "utf-8")
    run(a, "status")
    run(a, "commit", "-m", "Первая версия")
    run(a, "commit", "-m", "пусто")  # нечего фиксировать — без ошибки
    run(a, "push")
    run(BASE, "projects")
    n_msgs = len(saved_messages())
    assert n_msgs == 3, f"ожидалось 3 сообщения (ключ, пакет, голова), а их {n_msgs}"

    # 2. Clone
    run(BASE, "clone", "demo", "b")
    fa, fb = files(a), files(b)
    del fa["node_modules/junk.js"]
    assert fa == fb, "клон отличается от оригинала"

    # 3. Параллельные изменения разных строк → автоматическое слияние
    t = (a / "README.md").read_text("utf-8").replace("строка 2", "строка 2 (из A)")
    (a / "README.md").write_text(t, "utf-8")
    run(a, "commit", "-m", "Правка в A")
    run(a, "push")
    t = (b / "README.md").read_text("utf-8").replace("строка 5", "строка 5 (из B)")
    (b / "README.md").write_text(t, "utf-8")
    (b / "src" / "app" / "util.py").write_text("X = 1\n", "utf-8")
    run(b, "commit", "-m", "Правка в B")
    run(b, "push", expect=1)  # в Telegram есть новые коммиты
    run(b, "pull")
    readme = (b / "README.md").read_text("utf-8")
    assert "(из A)" in readme and "(из B)" in readme, readme
    run(b, "push")
    run(a, "pull")  # перемотка вперёд
    assert files(a).get("README.md") == files(b)["README.md"]
    assert (a / "src" / "app" / "util.py").exists()

    # 4. Конфликт
    (a / "src" / "app" / "main.py").write_text("print('A')\n", "utf-8")
    run(a, "commit", "-m", "A меняет main")
    run(a, "push")
    (b / "src" / "app" / "main.py").write_text("print('B')\n", "utf-8")
    run(b, "commit", "-m", "B меняет main")
    run(b, "pull", expect=1)
    content = (b / "src" / "app" / "main.py").read_text("utf-8")
    assert "<<<<<<<" in content and "print('A')" in content and "print('B')" in content, content
    (b / "src" / "app" / "main.py").write_text("print('A and B')\n", "utf-8")
    run(b, "commit", "-m", "Разрешение конфликта")
    run(b, "push")
    run(b, "log", "--oneline")

    # 5. Ветки
    run(a, "pull")
    run(a, "checkout", "-b", "feature")
    (a / "feature.txt").write_text("новая функция\n", "utf-8")
    run(a, "commit", "-m", "Фича")
    run(a, "push")
    run(b, "fetch")
    run(b, "branch")
    run(b, "checkout", "feature")
    assert (b / "feature.txt").exists()
    run(b, "checkout", "main")
    assert not (b / "feature.txt").exists()
    run(b, "merge", "feature")
    assert (b / "feature.txt").exists()

    # 6. Изменение одного куска большого файла → загружается мало данных
    run(a, "checkout", "main")
    run(a, "pull")
    big[100] ^= 0xFF
    (a / "assets" / "video.bin").write_bytes(big)
    run(a, "commit", "-m", "Правка большого файла")
    before = {k for k in saved_messages()}
    run(a, "push")
    new = [k for k in saved_messages() if k not in before]
    sizes = [(BASE / "saved" / "files" / k).stat().st_size for k in new]
    # меняется ровно один кусок: не больше максимального размера куска (16 МБ) из 40
    assert len(new) == 1 and sizes[0] < 17 * 1024 * 1024, f"загружено слишком много: {sizes}"
    print(f"после правки 1 байта в 40 МБ файле отправлено {sizes[0] / 1048576:.1f} МБ")

    # 6b. FastCDC: вставка данных в НАЧАЛО большого файла не перезаливает весь файл
    huge = os.urandom(48 * 1024 * 1024)
    (a / "assets" / "huge.bin").write_bytes(huge)
    run(a, "commit", "-m", "Большой файл 48 МБ")
    run(a, "push")
    (a / "assets" / "huge.bin").write_bytes(b"INSERTED" * 1000 + huge)
    run(a, "commit", "-m", "Вставка в начало")
    before = set(saved_messages())
    run(a, "push")
    new = [k for k in saved_messages() if k not in before]
    sent = sum((BASE / "saved" / "files" / k).stat().st_size for k in new)
    # FastCDC восстанавливает границы кусков сразу после вставки: меняются 1–2 куска
    assert sent < 33 * 1024 * 1024, f"после вставки отправлено {sent / 1048576:.1f} МБ из 48"
    print(f"после вставки в начало 48 МБ файла отправлено {sent / 1048576:.1f} МБ")

    # 7. Частичное скачивание папки без истории
    c.mkdir()
    run(BASE, "get", "demo", "src/app", "-o", str(c))
    assert (c / "main.py").read_text("utf-8") == "print('A and B')\n"
    assert (c / "util.py").exists() and not (c / "README.md").exists()
    run(BASE, "get", "demo", "README.md", "-o", str(c))
    assert (c / "README.md").exists()

    # 8. Возврат к старой версии
    run(a, "log", "-n", "3", "--oneline")
    run(a, "status")

    # 9. Неверный пароль на «другом компьютере»
    os.environ["TGVC_HOME"] = str(BASE / "home2")
    os.environ["TGVC_PASSWORD"] = "wrong password!!"
    run(BASE, "login", expect=1)
    os.environ["TGVC_PASSWORD"] = "correct horse battery"
    run(BASE, "login")
    run(BASE, "clone", "demo", "d")
    assert files(BASE / "d")["assets/video.bin"] == bytes(big)

    # 10. В «Избранном» нет открытых данных
    for f in (BASE / "saved" / "files").iterdir():
        assert b"print(" not in f.read_bytes(), "найден незашифрованный текст"

    print("\nВСЕ ТЕСТЫ ПРОЙДЕНЫ")


if __name__ == "__main__":
    try:
        main_test()
    finally:
        shutil.rmtree(BASE, ignore_errors=True)
