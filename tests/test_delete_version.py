"""Тест удаления версий файла и автосинхронизации папки.

Запуск:  .venv\\Scripts\\python.exe tests\\test_delete_version.py
"""

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

BASE = Path(tempfile.mkdtemp(prefix="tgvc-delver-"))
os.environ["TGVC_HOME"] = str(BASE / "home")
os.environ["TGVC_REMOTE"] = "local:" + str(BASE / "saved")
os.environ["TGVC_PASSWORD"] = "correct horse battery"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tgvc import keys, sync  # noqa: E402
from tgvc.cli import main  # noqa: E402
from tgvc.errors import TGVCError  # noqa: E402
from tgvc.keys import load_cipher  # noqa: E402
from tgvc.remote import open_remote  # noqa: E402
from tgvc.repo import Repo  # noqa: E402


def run(cwd, *args):
    old = os.getcwd()
    os.chdir(cwd)
    try:
        return main(list(args))
    finally:
        os.chdir(old)


def docs(project):
    msgs = json.loads((BASE / "saved" / "messages.json").read_text("utf-8"))["messages"]
    return [m for m in msgs.values()
            if "#tgvc_file" in (m.get("text") or "") and f"project: {project}" in m["text"]]


def texts(d, path="a.txt"):
    repo = Repo(d)
    return [repo.store.read_file_bytes(oid).decode() for _, _, oid, _ in repo.file_history(path)]


def make(name):
    d = BASE / name
    d.mkdir()
    (d / "b.txt").write_text("stays")
    run(d, "init", "--name", name)
    for v in ("v1", "v2", "v3"):
        (d / "a.txt").write_text(v)
        run(d, "commit", "-m", v)
    assert run(d, "push") in (0, None)
    return d


def delete(d, text):
    repo = Repo(d)
    oid = next(o for _, _, o, _ in repo.file_history("a.txt") if repo.store.read_file_bytes(o).decode() == text)
    n = repo.delete_file_version("a.txt", oid)
    assert n == 1, n
    branches = [b for b in repo.refs["heads"] if b in repo.refs["remote"]] or None
    forget = () if repo.references(oid) else (oid,)
    sync.push(repo, open_remote(), load_cipher(), branches=branches, log=lambda *_: None,
              force=True, forget=forget)
    return oid


def check(name, encrypted):
    keys.set_encryption(encrypted)
    d = make(name)
    other = BASE / f"{name}-other"
    run(BASE, "clone", name, str(other))  # второй компьютер, склонирован до удаления
    before = len(docs(name))

    repo = Repo(d)
    cur = repo.file_history("a.txt")[0][2]
    try:
        repo.delete_file_version("a.txt", cur)
        raise AssertionError("текущая версия удалилась")
    except TGVCError:
        pass

    delete(d, "v2")
    assert texts(d) == ["v3", "v1"], texts(d)
    assert (d / "a.txt").read_text() == "v3"
    assert Repo(d).sync_state() == "synced"
    if not encrypted:
        assert len(docs(name)) == before - 1, (before, len(docs(name)))  # документ v2 удалён

    fresh = BASE / f"{name}-fresh"
    run(BASE, "clone", name, str(fresh))
    assert texts(fresh) == ["v3", "v1"], texts(fresh)

    msg, conflicts = sync.pull(Repo(other), open_remote(), load_cipher(), log=lambda *_: None)
    assert "удалены версии" in msg, msg
    assert texts(other) == ["v3", "v1"], texts(other)
    assert (other / "a.txt").read_text() == "v3" and (other / "b.txt").read_text() == "stays"

    # после удаления работа продолжается как обычно
    (other / "a.txt").write_text("v4")
    run(other, "commit", "-m", "v4")
    assert run(other, "push") in (0, None)
    run(d, "pull")
    assert texts(d) == ["v4", "v3", "v1"], texts(d)
    print(f"✓ удаление версии ({'с шифрованием' if encrypted else 'без шифрования'}): "
          "история, клон, второй компьютер")


def test_autosync():
    from PySide6.QtCore import QCoreApplication
    from tgvc.gui import autosync

    QCoreApplication.instance() or QCoreApplication([])
    keys.set_encryption(False)
    d = BASE / "auto"
    d.mkdir()
    (d / "x.txt").write_text("1")
    run(d, "init", "--name", "auto")

    class FakeWorker:
        idle = True

        def remote_and_key(self):
            return open_remote(), load_cipher()

    a = autosync.AutoSync(FakeWorker())
    a.timer.stop()
    path = str(d)
    assert a._sync_one(path, 100.0) is None  # заметили изменения — ждём тишины
    (d / "x.txt").write_text("2")
    assert a._sync_one(path, 103.0) is None  # файл ещё меняется — отсчёт заново
    assert a._sync_one(path, 106.0) is None  # прошло 3 с — рано
    text = a._sync_one(path, 108.5)
    assert text and "x.txt" in text, text
    repo = Repo(d)
    assert repo.status().clean and repo.sync_state() == "synced"
    assert a._sync_one(path, 200.0) is None  # изменений нет — ничего не делаем

    # отправка не удалась — следующий раз продолжает без нового коммита
    (d / "y.txt").write_text("new")
    a._sync_one(path, 300.0)
    orig = sync.push
    sync.push = lambda *a_, **k: (_ for _ in ()).throw(ConnectionError("нет сети"))
    try:
        a._sync_one(path, 310.0)
        raise AssertionError("ошибка не дошла")
    except ConnectionError:
        pass
    finally:
        sync.push = orig
    assert Repo(d).sync_state() == "ahead"
    assert a._sync_one(path, 400.0)  # «отправка продолжена»
    assert Repo(d).sync_state() == "synced"
    clone = BASE / "auto-clone"
    run(BASE, "clone", "auto", str(clone))
    assert (clone / "y.txt").read_text() == "new" and (clone / "x.txt").read_text() == "2"

    autosync.set_enabled(path, True)
    assert autosync.is_enabled(path)
    autosync.set_enabled(path, False)
    assert not autosync.is_enabled(path)
    print("✓ автосинхронизация: ждёт тишины, сохраняет, отправляет, докачивает после ошибки")


if __name__ == "__main__":
    try:
        run(BASE, "login")
        check("plain", False)
        check("enc", True)
        test_autosync()
        print("\nУДАЛЕНИЕ ВЕРСИЙ И АВТОСИНХРОНИЗАЦИЯ: ВСЕ ТЕСТЫ ПРОЙДЕНЫ")
    finally:
        shutil.rmtree(BASE, ignore_errors=True)
