"""Тест режима без шифрования: файлы лежат в «Избранном» обычными документами.

Запуск:  .venv\\Scripts\\python.exe tests\\test_plain.py
"""

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

BASE = Path(tempfile.mkdtemp(prefix="tgvc-plain-"))
os.environ["TGVC_HOME"] = str(BASE / "home")
os.environ["TGVC_REMOTE"] = "local:" + str(BASE / "saved")
os.environ["TGVC_PASSWORD"] = "correct horse battery"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tgvc import keys, sync  # noqa: E402
from tgvc.cli import main  # noqa: E402
from tgvc.errors import TGVCError  # noqa: E402
from tgvc.remote import open_remote  # noqa: E402
from tgvc.repo import Repo  # noqa: E402


def run(cwd, *args):
    old = os.getcwd()
    os.chdir(cwd)
    try:
        assert main(list(args)) in (0, None), args
    finally:
        os.chdir(old)


def messages():
    msgs = json.loads((BASE / "saved" / "messages.json").read_text("utf-8"))["messages"]
    return [{"id": int(k), **v} for k, v in msgs.items()]


def files(root: Path) -> dict:
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for p in root.rglob("*") if p.is_file() and ".tgvc" not in p.parts}


def test():
    run(BASE, "login")  # ключ создан — зашифрованный проект для проверки совместимости
    enc = BASE / "enc"
    enc.mkdir()
    (enc / "secret.txt").write_text("тайна", "utf-8")
    run(enc, "init", "--name", "enc")
    run(enc, "commit", "-m", "1")
    run(enc, "push")

    keys.set_encryption(False)
    assert keys.load_cipher().plain

    a = BASE / "a"
    (a / "photos").mkdir(parents=True)
    (a / "photos" / "Blood.png").write_bytes(b"\x89PNG" + os.urandom(3000))
    (a / "notes.txt").write_text("привет", "utf-8")
    big = os.urandom(9 * 1024 * 1024)  # > 4 МБ — большой файл (куски FastCDC)
    (a / "video.bin").write_bytes(big)
    run(a, "init", "--name", "open")
    run(a, "commit", "-m", "1")
    run(a, "push")

    docs = [m for m in messages() if "#tgvc_file" in (m.get("text") or "")]
    names = sorted(m.get("filename") for m in docs)
    print("документы:", names)
    assert names == [".tgvcignore", "Blood.png", "notes.txt", "video.bin"], names
    # документ — это сам файл, без шифрования и сжатия
    blood = next(m for m in docs if m.get("filename") == "Blood.png")
    stored = BASE / "saved" / "files" / str(blood["id"])
    assert stored.read_bytes() == (a / "photos" / "Blood.png").read_bytes()

    # повторная отправка неизменённого файла не создаёт дублей
    (a / "notes.txt").write_text("привет 2", "utf-8")
    run(a, "commit", "-m", "2")
    run(a, "push")
    docs2 = [m for m in messages() if "#tgvc_file" in (m.get("text") or "")]
    assert len(docs2) == 5, len(docs2)

    # клон без ключа шифрования
    os.remove(keys.config.key_path())
    run(BASE, "clone", "open", str(BASE / "b"))
    assert files(BASE / "b") == files(a), "клон отличается"
    n = sync.get(open_remote(), keys.load_cipher(), "open", "video.bin", BASE / "v.bin")
    assert n == 1 and (BASE / "v.bin").read_bytes() == big

    # зашифрованный проект без ключа не открывается, с понятной ошибкой
    try:
        run(BASE, "clone", "enc", str(BASE / "e"))
    except AssertionError:
        pass
    else:
        raise AssertionError("зашифрованный проект открылся без ключа")
    rp = sync.RemoteProject(open_remote(), keys.load_cipher(), "x", "enc",
                            sync.find_project(open_remote(), "enc")["msg"])
    try:
        rp.load()
    except TGVCError as e:
        assert "зашифрован" in str(e), e
    assert [p["encrypted"] for p in sorted(sync.list_projects(open_remote()), key=lambda p: p["name"])] == [True, False]

    # pull изменений в открытом проекте
    (a / "photos" / "new.jpg").write_bytes(b"jpg" * 100)
    run(a, "commit", "-m", "3")
    run(a, "push")
    run(BASE / "b", "pull")
    assert files(BASE / "b") == files(a)
    assert Repo(BASE / "b").sync_state() == "synced"
    print("\nРЕЖИМ БЕЗ ШИФРОВАНИЯ: ВСЕ ТЕСТЫ ПРОЙДЕНЫ")


if __name__ == "__main__":
    try:
        test()
    finally:
        shutil.rmtree(BASE, ignore_errors=True)
