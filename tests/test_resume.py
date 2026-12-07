"""Тест докачки: оборванная или остановленная отправка продолжается с места остановки.

Запуск:  .venv\\Scripts\\python.exe tests\\test_resume.py
"""

import functools
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

BASE = Path(tempfile.mkdtemp(prefix="tgvc-resume-"))
os.environ["TGVC_HOME"] = str(BASE / "home")
os.environ["TGVC_REMOTE"] = "local:" + str(BASE / "saved")
os.environ["TGVC_PASSWORD"] = "correct horse battery"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tgvc import keys, pack, sync  # noqa: E402
from tgvc.cli import main  # noqa: E402
from tgvc.remote import open_remote  # noqa: E402
from tgvc.remote.local import LocalRemote  # noqa: E402
from tgvc.repo import Repo  # noqa: E402

sync.CHECKPOINT_EVERY = 0  # сохранять после каждого файла
ORIG_SEND = LocalRemote.send_file


def run(cwd, *args):
    old = os.getcwd()
    os.chdir(cwd)
    try:
        return main(list(args))
    finally:
        os.chdir(old)


def push_broken(d):
    try:
        run(d, "push")
    except ConnectionError:
        return True
    return False


def messages(tag):
    msgs = json.loads((BASE / "saved" / "messages.json").read_text("utf-8"))["messages"]
    return [{"id": int(k), **m} for k, m in msgs.items() if tag in (m.get("text") or "")]


def files(root: Path) -> dict:
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for p in root.rglob("*") if p.is_file() and ".tgvc" not in p.parts}


def fail_after(n):
    """send_file падает на (n+1)-й отправке — как обрыв связи."""
    state = {"left": n}

    def send(self, *a, **k):
        if state["left"] == 0:
            raise ConnectionError("обрыв связи (тест)")
        state["left"] -= 1
        return ORIG_SEND(self, *a, **k)
    return send


def make_project(name, count, size):
    d = BASE / name
    (d / "sub").mkdir(parents=True)
    for i in range(count):
        (d / ("sub" if i % 3 == 0 else ".") / f"f{i:03}.bin").write_bytes(os.urandom(size + i))
    run(d, "init", "--name", name)
    run(d, "commit", "-m", "1")
    return d


def push_ok(d):
    LocalRemote.send_file = ORIG_SEND
    assert run(d, "push") in (0, None)
    assert Repo(d).sync_state() == "synced"


def test_plain_resume():
    keys.set_encryption(False)
    d = make_project("plain", 30, 1500)
    LocalRemote.send_file = fail_after(12)
    assert push_broken(d)  # обрыв — отправлено 12 файлов
    assert len(messages("#tgvc_file")) == 12
    push_ok(d)
    docs = messages("#tgvc_file")
    assert len(docs) == 31, len(docs)  # 30 файлов + .tgvcignore, без повторов
    run(BASE, "clone", "plain", str(BASE / "plain-clone"))
    assert files(BASE / "plain-clone") == files(d)
    print("✓ без шифрования: продолжение после обрыва без повторной отправки")


def test_encrypted_resume():
    keys.set_encryption(True)
    sync.write_pack = functools.partial(pack.write_pack, max_size=40 * 1024)  # много маленьких пакетов
    d = make_project("enc", 40, 6000)
    LocalRemote.send_file = fail_after(3)
    assert push_broken(d)
    def enc_packs():
        return [m for m in messages("#tgvc_pack") if m["text"].splitlines()[1] == "project: enc"]
    assert len(enc_packs()) == 3, len(enc_packs())
    push_ok(d)
    packs = enc_packs()
    run(BASE, "clone", "enc", str(BASE / "enc-clone"))
    assert files(BASE / "enc-clone") == files(d)
    sizes = sum((BASE / "saved" / "files" / str(m["id"])).stat().st_size for m in packs)
    assert sizes < 40 * 6100 * 1.2, sizes  # повторно ничего не отправлялось
    print(f"✓ с шифрованием: {len(packs)} пакетов, продолжение после обрыва, клон совпадает")
    sync.write_pack = pack.write_pack


def test_cancel():
    keys.set_encryption(False)
    d = make_project("cancel", 20, 1000)
    seen = []

    def listener(st):
        seen.append(st["done"])
        if st["done"] >= 5:
            sync.cancel_event.set()
    sync.queue_listener = listener
    try:
        assert run(d, "push") == 1  # PushCancelled
    finally:
        sync.queue_listener = None
    sent = len([m for m in messages("#tgvc_file") if "project: cancel" in m["text"]])
    assert 5 <= sent < 21, sent
    head = sync.find_project(open_remote(), "cancel")
    assert head, "точка сохранения не записана"
    push_ok(d)
    assert len([m for m in messages("#tgvc_file") if "project: cancel" in m["text"]]) == 21
    print(f"✓ остановка: отправлено {sent}, затем продолжено до конца")


if __name__ == "__main__":
    try:
        run(BASE, "login")
        test_plain_resume()
        test_encrypted_resume()
        test_cancel()
        print("\nДОКАЧКА: ВСЕ ТЕСТЫ ПРОЙДЕНЫ")
    finally:
        shutil.rmtree(BASE, ignore_errors=True)
