"""Командная строка T-Hub."""

import argparse
import difflib
import sys
import time
from datetime import datetime
from pathlib import Path

from . import __version__, config, sync
from .errors import TGVCError
from .keys import load_cipher, setup_key
from .merge import is_text
from .remote import open_remote
from .repo import Repo


def _remote_and_key():
    return open_remote(), load_cipher()


# ---- команды ---------------------------------------------------------------------

def cmd_login(a):
    import os
    from .app_credentials import get_api
    cfg = config.load_config()
    if not os.environ.get("TGVC_REMOTE") and cfg.get("backend", "telegram") == "telegram":
        if a.api_id or get_api() is None:
            print("Нужны api_id и api_hash: https://my.telegram.org → API development tools")
            cfg["api_id"] = int(a.api_id or input("api_id: ").strip())
            cfg["api_hash"] = a.api_hash or input("api_hash: ").strip()
            config.save_config(cfg)
    remote = open_remote(interactive_login=True)
    try:
        me = remote.me()
        cfg = config.load_config()
        cfg.setdefault("author", me["name"])
        config.save_config(cfg)
        print(f"Вход выполнен: {me['name']}")
        setup_key(remote, me["id"])
        print("Ключ шифрования готов.")
    finally:
        remote.close()


def cmd_whoami(a):
    remote = open_remote()
    try:
        me = remote.me()
        print(f"{me['name']} (id {me['id']})")
        print(f"Автор коммитов: {config.load_config().get('author', me['name'])}")
    finally:
        remote.close()


def cmd_config(a):
    cfg = config.load_config()
    if a.value is None:
        print(cfg.get(a.key, ""))
    else:
        cfg[a.key] = a.value
        config.save_config(cfg)


def cmd_projects(a):
    remote = open_remote()
    try:
        projects = sync.list_projects(remote)
        if not projects:
            print("В «Избранном» пока нет проектов T-Hub.")
        for p in projects:
            print(f"{p['name']:<30} id {p['id']}  версия {p['version']}")
    finally:
        remote.close()


def cmd_init(a):
    root = Path(a.path or ".")
    name = a.name or root.resolve().name
    repo = Repo.create(root, name, branch=a.branch)
    print(f"Создан проект «{name}» (id {repo.cfg['project_id']}) в {repo.root}")
    print("Дальше: tgvc commit -m \"Первая версия\" и tgvc push")


def cmd_status(a):
    repo = Repo.find()
    where = f"ветка {repo.branch}" if repo.branch else f"коммит {repo.head()[:10]} (вне ветки)"
    print(f"Проект «{repo.cfg['name']}», {where}")
    if repo.branch:
        local, rem = repo.head(), repo.refs["remote"].get(repo.branch)
        if rem and local != rem:
            if repo.store.has(rem) and local and repo.is_ancestor(rem, local):
                print("  Есть неотправленные коммиты (tgvc push)")
            elif local and repo.store.has(rem) and repo.is_ancestor(local, rem):
                print("  В Telegram есть новые коммиты (tgvc pull)")
            else:
                print("  Ветка разошлась с Telegram (tgvc pull, затем push)")
        elif not rem and local:
            print("  Ветка ещё не отправлена в Telegram")
    if repo.cfg.get("merge_head"):
        print("  Идёт слияние: разрешите конфликты и выполните tgvc commit")
    st = repo.status()
    if st.clean:
        print("Изменений нет.")
        return
    for p in st.added:
        print(f"  + {p}")
    for p in st.modified:
        print(f"  ~ {p}")
    for p in st.deleted:
        print(f"  - {p}")


def cmd_diff(a):
    repo = Repo.find()
    st = repo.status()
    old = repo.head_flat()
    for p in st.modified + st.added + st.deleted:
        before = repo.store.read_file_bytes(old[p][0]) if p in old else b""
        fp = repo.root / p
        after = fp.read_bytes() if fp.exists() else b""
        if not (is_text(before) and is_text(after)):
            print(f"Бинарный файл {p} изменён")
            continue
        sys.stdout.writelines(difflib.unified_diff(
            before.decode().splitlines(True), after.decode().splitlines(True),
            f"a/{p}", f"b/{p}"))
        if after and not after.endswith(b"\n"):
            print()


def cmd_commit(a):
    repo = Repo.find()
    cid = repo.commit(a.message, allow_empty=a.allow_empty)
    if cid is None:
        print("Нечего фиксировать — изменений нет.")
    else:
        print(f"[{repo.branch or 'вне ветки'} {cid[:10]}] {a.message}")


def cmd_log(a):
    repo = Repo.find()
    start = repo.resolve(a.ref) if a.ref else None
    marks = {}
    for b, c in repo.refs["heads"].items():
        marks.setdefault(c, []).append(b)
    for b, c in repo.refs["remote"].items():
        marks.setdefault(c, []).append(f"telegram/{b}")
    any_ = False
    for cid, c in repo.log(start, a.limit):
        any_ = True
        tag = f" ({', '.join(marks[cid])})" if cid in marks else ""
        date = datetime.fromtimestamp(c["time"]).strftime("%Y-%m-%d %H:%M")
        merge = " [слияние]" if len(c["parents"]) > 1 else ""
        if a.oneline:
            print(f"{cid[:10]}{tag} {c['message'].splitlines()[0] if c['message'] else ''}")
        else:
            print(f"коммит {cid}{tag}{merge}\nАвтор: {c['author']}\nДата:  {date}\n\n    {c['message']}\n")
    if not any_:
        print("Коммитов пока нет.")


def cmd_branch(a):
    repo = Repo.find()
    if a.delete:
        repo.delete_branch(a.delete)
        print(f"Ветка {a.delete} удалена локально.")
        return
    if a.name:
        repo.create_branch(a.name, a.start)
        print(f"Создана ветка {a.name}")
        return
    for b in sorted(repo.refs["heads"]):
        print(("* " if b == repo.branch else "  ") + b)
    for b in sorted(repo.refs["remote"]):
        print(f"  telegram/{b}")


def cmd_checkout(a):
    repo = Repo.find()
    print(repo.checkout(a.target, force=a.force, create=a.b))


def _report_merge(msg, conflicts):
    print(msg)
    if conflicts:
        print("Конфликты в файлах:")
        for p in conflicts:
            print(f"  ! {p}")
        print("Исправьте файлы (маркеры <<<<<<< ======= >>>>>>>) и выполните tgvc commit -m \"...\"")
        return 1
    return 0


def cmd_merge(a):
    repo = Repo.find()
    return _report_merge(*repo.merge(repo.resolve(a.target), a.target))


def cmd_push(a):
    repo = Repo.find()
    remote, cipher = _remote_and_key()
    try:
        branches = list(repo.refs["heads"]) if a.all else ([a.branch] if a.branch else None)
        print(sync.push(repo, remote, cipher, branches))
    finally:
        remote.close()


def cmd_fetch(a):
    repo = Repo.find()
    remote, cipher = _remote_and_key()
    try:
        rp = sync.fetch(repo, remote, cipher)
        if rp is None:
            print("Проект ещё не отправлен в Telegram.")
        else:
            for b, c in rp.head["refs"].items():
                print(f"  telegram/{b} → {c[:10]}")
    finally:
        remote.close()


def cmd_pull(a):
    repo = Repo.find()
    remote, cipher = _remote_and_key()
    try:
        return _report_merge(*sync.pull(repo, remote, cipher))
    finally:
        remote.close()


def cmd_clone(a):
    remote, cipher = _remote_and_key()
    try:
        repo = sync.clone(remote, cipher, a.project, Path(a.dest) if a.dest else None, a.branch)
        print(f"Проект скачан в {repo.root} (ветка {repo.branch})")
    finally:
        remote.close()


def cmd_get(a):
    remote, cipher = _remote_and_key()
    try:
        n = sync.get(remote, cipher, a.project, a.path or "", Path(a.dest or "."), a.branch)
        print(f"Скачано файлов: {n}")
    finally:
        remote.close()


def cmd_watch(a):
    """Следит за папкой и автоматически делает commit (и push) при изменениях."""
    repo = Repo.find()
    print(f"Наблюдение за {repo.root} (каждые {a.interval} с). Ctrl+C — выход.")
    try:
        while True:
            time.sleep(a.interval)
            if repo.cfg.get("merge_head") or repo.status().clean:
                continue
            cid = repo.commit(f"Автосохранение {datetime.now():%Y-%m-%d %H:%M:%S}")
            if cid:
                print(f"Зафиксировано {cid[:10]}")
                if a.push:
                    remote, cipher = _remote_and_key()
                    try:
                        print(sync.push(repo, remote, cipher))
                    except TGVCError as e:
                        print(f"push не удался: {e}")
                    finally:
                        remote.close()
    except KeyboardInterrupt:
        print()


# ---- разбор аргументов -----------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="tgvc", description="Система контроля версий в «Избранном» Telegram")
    p.add_argument("--version", action="version", version=f"tgvc {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True, metavar="команда")

    s = sub.add_parser("login", help="войти в Telegram и настроить ключ шифрования")
    s.add_argument("--api-id")
    s.add_argument("--api-hash")
    s.set_defaults(func=cmd_login)

    sub.add_parser("whoami", help="текущий аккаунт").set_defaults(func=cmd_whoami)

    s = sub.add_parser("config", help="прочитать/изменить настройку (например author)")
    s.add_argument("key")
    s.add_argument("value", nargs="?")
    s.set_defaults(func=cmd_config)

    sub.add_parser("projects", help="список проектов в «Избранном»").set_defaults(func=cmd_projects)

    s = sub.add_parser("init", help="создать проект в текущей папке")
    s.add_argument("path", nargs="?")
    s.add_argument("--name")
    s.add_argument("--branch", default="main")
    s.set_defaults(func=cmd_init)

    sub.add_parser("status", help="изменения в рабочей папке").set_defaults(func=cmd_status)
    sub.add_parser("diff", help="построчные изменения").set_defaults(func=cmd_diff)

    s = sub.add_parser("commit", help="зафиксировать версию")
    s.add_argument("-m", "--message", required=True)
    s.add_argument("--allow-empty", action="store_true")
    s.set_defaults(func=cmd_commit)

    s = sub.add_parser("log", help="история коммитов")
    s.add_argument("ref", nargs="?")
    s.add_argument("-n", "--limit", type=int, default=50)
    s.add_argument("--oneline", action="store_true")
    s.set_defaults(func=cmd_log)

    s = sub.add_parser("branch", help="список / создание / удаление веток")
    s.add_argument("name", nargs="?")
    s.add_argument("start", nargs="?")
    s.add_argument("-d", "--delete", metavar="ВЕТКА")
    s.set_defaults(func=cmd_branch)

    s = sub.add_parser("checkout", help="переключиться на ветку или коммит")
    s.add_argument("target")
    s.add_argument("-b", action="store_true", help="создать новую ветку")
    s.add_argument("-f", "--force", action="store_true", help="отбросить незафиксированные изменения")
    s.set_defaults(func=cmd_checkout)

    s = sub.add_parser("merge", help="слить ветку в текущую")
    s.add_argument("target")
    s.set_defaults(func=cmd_merge)

    s = sub.add_parser("push", help="отправить коммиты в «Избранное»")
    s.add_argument("branch", nargs="?")
    s.add_argument("--all", action="store_true")
    s.set_defaults(func=cmd_push)

    sub.add_parser("fetch", help="получить изменения без слияния").set_defaults(func=cmd_fetch)
    sub.add_parser("pull", help="получить изменения и слить с текущей веткой").set_defaults(func=cmd_pull)

    s = sub.add_parser("clone", help="скачать проект из «Избранного»")
    s.add_argument("project", help="имя или id проекта")
    s.add_argument("dest", nargs="?")
    s.add_argument("-b", "--branch")
    s.set_defaults(func=cmd_clone)

    s = sub.add_parser("get", help="скачать файл или папку проекта (без истории)")
    s.add_argument("project")
    s.add_argument("path", nargs="?", help="путь внутри проекта; пусто — весь проект")
    s.add_argument("-o", "--dest")
    s.add_argument("-b", "--branch", help="ветка или id коммита")
    s.set_defaults(func=cmd_get)

    s = sub.add_parser("watch", help="автоматически фиксировать изменения")
    s.add_argument("--interval", type=float, default=10)
    s.add_argument("--push", action="store_true", help="сразу отправлять в Telegram")
    s.set_defaults(func=cmd_watch)
    return p


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    args = build_parser().parse_args(argv)
    try:
        return args.func(args) or 0
    except TGVCError as e:
        print(f"Ошибка: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nПрервано.", file=sys.stderr)
        return 130
