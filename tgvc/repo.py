"""Локальный репозиторий: рабочая папка + служебная папка .tgvc.

.tgvc/
  config.json   — id и имя проекта, сообщение-«голова» в Telegram, текущая ветка
  refs.json     — {"heads": {ветка: коммит}, "remote": {ветка: коммит}}
  index.json    — кеш хешей файлов {путь: [размер, mtime_ns, id]}
  objects/      — локальные объекты (сжатые)
"""

import fnmatch
import getpass
import json
import os
import secrets
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

from . import config
from .errors import DirtyWorktree, ProjectMissing, TGVCError
from .merge import is_text, merge_lines
from .objects import BLOB, COMMIT, TREE, ObjectStore, dumps

DIRNAME = ".tgvc"
IGNORE_FILE = ".tgvcignore"
DEFAULT_IGNORE = [DIRNAME, ".git", "__pycache__", "*.tgvc-tmp", ".DS_Store", "Thumbs.db"]


@dataclass
class Status:
    added: list[str] = field(default_factory=list)
    modified: list[str] = field(default_factory=list)
    deleted: list[str] = field(default_factory=list)

    @property
    def clean(self) -> bool:
        return not (self.added or self.modified or self.deleted)


class Repo:
    def __init__(self, root: Path):
        self.root = Path(root).resolve()
        self.dir = self.root / DIRNAME
        if not (self.dir / "config.json").is_file():
            # без этой проверки ObjectStore создал бы пустую .tgvc/objects на месте удалённой папки,
            # и «воскресший» проект без настроек появлялся бы в списке вторым, ломая просмотр
            raise ProjectMissing(f"Папка проекта не найдена: {self.root}. Её удалили или переместили.")
        self.store = ObjectStore(self.dir / "objects")
        self.cfg = config.read_json(self.dir / "config.json", {})
        self.refs = config.read_json(self.dir / "refs.json", {"heads": {}, "remote": {}})

    # ---- создание / поиск ----------------------------------------------------

    @classmethod
    def find(cls, start: Path | None = None) -> "Repo":
        p = Path(start or os.getcwd()).resolve()
        for cand in [p, *p.parents]:
            if (cand / DIRNAME / "config.json").exists():
                return cls(cand)
        raise TGVCError("Это не проект T-Hub (папка .tgvc не найдена). Выполните tgvc init или tgvc clone.")

    @classmethod
    def create(cls, root: Path, name: str, project_id: str | None = None,
               head_msg: int | None = None, branch: str = "main") -> "Repo":
        root = Path(root).resolve()
        if (root / DIRNAME).exists():
            raise TGVCError(f"В {root} уже есть проект T-Hub.")
        root.mkdir(parents=True, exist_ok=True)
        (root / DIRNAME / "objects").mkdir(parents=True)
        config.write_json(root / DIRNAME / "config.json", {
            "project_id": project_id or secrets.token_hex(6),
            "name": name,
            "head_msg": head_msg,
            "branch": branch,
            "detached": None,
            "merge_head": None,
        })
        config.write_json(root / DIRNAME / "refs.json", {"heads": {}, "remote": {}})
        if not (root / IGNORE_FILE).exists() and project_id is None:
            (root / IGNORE_FILE).write_text(
                "# Шаблоны файлов, которые T-Hub не отслеживает (как .gitignore)\n"
                "# node_modules/\n# *.log\n", "utf-8")
        return cls(root)

    def save(self) -> None:
        config.write_json(self.dir / "config.json", self.cfg)
        config.write_json(self.dir / "refs.json", self.refs)

    # ---- ссылки ------------------------------------------------------------------

    @property
    def branch(self) -> str | None:
        return self.cfg.get("branch")

    def head(self) -> str | None:
        if self.branch:
            return self.refs["heads"].get(self.branch)
        return self.cfg.get("detached")

    def sync_state(self) -> str:
        """Состояние ветки относительно Telegram:
        empty | local (не отправлена) | synced | ahead | behind | diverged | detached."""
        if not self.branch:
            return "detached"
        local, rem = self.head(), self.refs["remote"].get(self.branch)
        if not local:
            return "behind" if rem else "empty"
        if not rem:
            return "local"
        if local == rem:
            return "synced"
        if self.store.has(rem) and self.is_ancestor(rem, local):
            return "ahead"
        if self.store.has(rem) and self.is_ancestor(local, rem):
            return "behind"
        return "diverged"

    def set_head(self, commit: str) -> None:
        if self.branch:
            self.refs["heads"][self.branch] = commit
        else:
            self.cfg["detached"] = commit
        self.save()

    def resolve(self, name: str) -> str:
        """Ветка (локальная или в Telegram) или префикс id коммита → id коммита."""
        if name in self.refs["heads"]:
            return self.refs["heads"][name]
        if name in self.refs["remote"]:
            return self.refs["remote"][name]
        if name.lower() == "head" and self.head():
            return self.head()
        if len(name) >= 4:
            pref = self.store.root / name[:2]
            if pref.is_dir():
                hits = [name[:2] + p.name for p in pref.iterdir() if (name[:2] + p.name).startswith(name)]
                hits = [h for h in hits if self.store.get(h)[0] == COMMIT]
                if len(hits) == 1:
                    return hits[0]
                if len(hits) > 1:
                    raise TGVCError(f"Префикс {name} неоднозначен.")
        raise TGVCError(f"Не найдена ветка или коммит: {name}")

    # ---- рабочая папка -------------------------------------------------------

    def _ignore_patterns(self) -> list[str]:
        pats = list(DEFAULT_IGNORE)
        f = self.root / IGNORE_FILE
        if f.exists():
            for line in f.read_text("utf-8", errors="replace").splitlines():
                line = line.strip()
                if line and not line.startswith("#"):
                    pats.append(line)
        return pats

    @staticmethod
    def _ignored(rel: str, is_dir: bool, pats: list[str]) -> bool:
        name = rel.rsplit("/", 1)[-1]
        for p in pats:
            if p.endswith("/"):
                if is_dir and (fnmatch.fnmatch(name, p[:-1]) or fnmatch.fnmatch(rel, p[:-1])):
                    return True
            elif fnmatch.fnmatch(name, p) or fnmatch.fnmatch(rel, p):
                return True
        return False

    def scan(self) -> dict[str, os.stat_result]:
        pats = self._ignore_patterns()
        out = {}
        for dirpath, dirnames, filenames in os.walk(self.root):
            rel_dir = os.path.relpath(dirpath, self.root).replace("\\", "/")
            rel_dir = "" if rel_dir == "." else rel_dir + "/"
            dirnames[:] = sorted(d for d in dirnames if not self._ignored(rel_dir + d, True, pats))
            for fn in filenames:
                rel = rel_dir + fn
                if not self._ignored(rel, False, pats):
                    try:
                        out[rel] = os.stat(os.path.join(dirpath, fn))
                    except OSError:
                        pass
        return out

    def hash_worktree(self, write: bool) -> dict[str, tuple[str, int]]:
        cache = config.read_json(self.dir / "index.json", {}) or {}
        new_cache = {}
        flat = {}
        todo: list[str] = []
        files = self.scan()
        self.last_scan = files  # для файлового браузера (размеры, даты)
        for rel, st in files.items():
            c = cache.get(rel)
            if c and c[0] == st.st_size and c[1] == st.st_mtime_ns and (not write or self.store.has(c[2])):
                flat[rel] = (c[2], st.st_size)
                new_cache[rel] = c
            else:
                todo.append(rel)
        # все изменённые файлы хешируются одним параллельным вызовом Rust-ядра
        for rel, (oid, size) in zip(todo, self.store.hash_files(self.root, todo, write)):
            st = files[rel]
            flat[rel] = (oid, size)
            new_cache[rel] = [st.st_size, st.st_mtime_ns, oid]
        if new_cache != cache:  # опрос из интерфейса не должен переписывать файл без изменений
            config.write_json(self.dir / "index.json", new_cache)
        return flat

    def head_flat(self) -> dict[str, tuple[str, int]]:
        return self.store.flatten(self.store.commit_tree(self.head()))

    def status(self) -> Status:
        old = self.head_flat()
        new = self.hash_worktree(write=False)
        st = Status()
        for p in sorted(set(old) | set(new)):
            if p not in old:
                st.added.append(p)
            elif p not in new:
                st.deleted.append(p)
            elif old[p][0] != new[p][0]:
                st.modified.append(p)
        return st

    # ---- коммиты -------------------------------------------------------------

    def author(self) -> str:
        return config.load_config().get("author") or getpass.getuser()

    def commit(self, message: str, allow_empty: bool = False) -> str | None:
        flat = self.hash_worktree(write=True)
        tree = self.store.write_tree(flat)
        parent = self.head()
        merge_head = self.cfg.get("merge_head")
        if parent and not merge_head and not allow_empty and self.store.commit_tree(parent) == tree:
            return None
        parents = [p for p in [parent, merge_head] if p]
        cid = self.store.put(COMMIT, dumps({
            "tree": tree, "parents": parents, "author": self.author(),
            "message": message, "time": int(time.time()),
        }))
        self.cfg["merge_head"] = None
        self.set_head(cid)
        from . import telemetry
        telemetry.track("commit", files=telemetry.bucket_count(len(flat)), merge=bool(merge_head))
        return cid

    def read_commit(self, cid: str) -> dict:
        return self.store.get_json(cid, COMMIT)

    def log(self, start: str | None = None, limit: int = 50):
        start = start or self.head()
        if not start:
            return
        seen = {start}
        queue = [(self.read_commit(start), start)]
        n = 0
        while queue and n < limit:
            queue.sort(key=lambda x: x[0]["time"], reverse=True)
            c, cid = queue.pop(0)
            yield cid, c
            n += 1
            for p in c["parents"]:
                if p not in seen and self.store.has(p):
                    seen.add(p)
                    queue.append((self.read_commit(p), p))

    def ancestors(self, cid: str) -> set[str]:
        out = set()
        dq = deque([cid])
        while dq:
            c = dq.popleft()
            if c in out or not self.store.has(c):
                continue
            out.add(c)
            dq.extend(self.read_commit(c)["parents"])
        return out

    def is_ancestor(self, anc: str, desc: str) -> bool:
        return anc in self.ancestors(desc)

    def merge_base(self, a: str, b: str) -> str | None:
        anc_a = self.ancestors(a)
        dq = deque([b])
        seen = set()
        while dq:
            c = dq.popleft()
            if c in seen:
                continue
            seen.add(c)
            if c in anc_a:
                return c
            if self.store.has(c):
                dq.extend(self.read_commit(c)["parents"])
        return None

    def _tree_changes(self, old: str | None, new: str, prefix: str = ""):
        """Файлы, добавленные или изменённые в дереве new относительно old: (путь, id)."""
        if old == new:
            return
        old_e = {e[0]: e for e in self.store.get_json(old, TREE)} if old else {}
        for name, kind, oid, _size in self.store.get_json(new, TREE):
            o = old_e.get(name)
            if o and o[2] == oid:
                continue  # поддерево не менялось — не заходим в него
            if kind == "d":
                yield from self._tree_changes(o[2] if o and o[1] == "d" else None, oid, prefix + name + "/")
            else:
                yield prefix + name, oid

    def version_counts(self, limit: int = 2000) -> dict[str, int]:
        """Сколько разных версий было у каждого файла в истории текущей ветки."""
        ids: dict[str, set] = {}
        for _cid, c in self.log(limit=limit):
            parent = c["parents"][0] if c["parents"] else None
            ptree = self.store.commit_tree(parent) if parent and self.store.has(parent) else None
            for path, oid in self._tree_changes(ptree, c["tree"]):
                ids.setdefault(path, set()).add(oid)
        return {p: len(s) for p, s in ids.items()}

    def entry_at(self, tree: str | None, path: str) -> tuple[str, int] | None:
        """(id, размер) файла по пути внутри дерева или None."""
        parts = path.split("/")
        for i, part in enumerate(parts):
            if not tree:
                return None
            e = next((x for x in self.store.get_json(tree, TREE) if x[0] == part), None)
            if e is None:
                return None
            if i == len(parts) - 1:
                return (e[2], e[3]) if e[1] == "f" else None
            if e[1] != "d":
                return None
            tree = e[2]
        return None

    def file_history(self, path: str, limit: int = 2000) -> list[tuple[str, dict, str, int]]:
        """Версии файла: [(коммит, данные коммита, id файла, размер)], новые первыми."""
        out = []
        for cid, c in self.log(limit=limit):
            cur = self.entry_at(c["tree"], path)
            if cur is None:
                continue
            parent = c["parents"][0] if c["parents"] else None
            prev = (self.entry_at(self.store.commit_tree(parent), path)
                    if parent and self.store.has(parent) else None)
            if prev is None or prev[0] != cur[0]:
                out.append((cid, c, cur[0], cur[1]))
        return out

    def delete_file_version(self, path: str, oid: str) -> int:
        """Удаляет версию файла из истории всех локальных веток. Возвращает число переписанных версий.

        В каждой версии проекта, где файл path имел содержимое oid, файл получает содержимое из
        предыдущей версии (или исчезает, если это была первая). Идентификаторы версий после
        этого меняются, поэтому затем нужна отправка с перезаписью (sync.push(force=True)).
        Текущую версию файла удалить нельзя — иначе она сразу вернулась бы как изменение.
        """
        head_entry = self.head_flat().get(path)
        if head_entry and head_entry[0] == oid:
            raise TGVCError("Это текущая версия файла. Сначала восстановите другую версию или измените файл.")
        disk = self.hash_worktree(write=False).get(path)
        if disk and disk[0] == oid:
            raise TGVCError("Эта версия сейчас лежит в папке проекта. Сначала сохраните или измените файл.")
        if self.cfg.get("merge_head"):
            raise TGVCError("Предыдущее слияние не завершено: разрешите конфликты и сделайте commit.")

        tips = [c for c in list(self.refs["heads"].values()) + [self.cfg.get("detached")] if c]
        # все версии в порядке «родители раньше детей»
        order: list[str] = []
        done: set[str] = set()
        for tip in tips:
            work = [(tip, False)]
            while work:
                cid, expanded = work.pop()
                if cid in done or not self.store.has(cid):
                    continue
                if expanded:
                    done.add(cid)
                    order.append(cid)
                else:
                    work.append((cid, True))
                    work.extend((p, False) for p in self.read_commit(cid)["parents"] if p not in done)

        new_id: dict[str, str] = {}
        changed = 0
        for cid in order:
            c = self.read_commit(cid)
            parents = [new_id.get(p, p) for p in c["parents"]]
            tree = c["tree"]
            cur = self.entry_at(tree, path)
            if cur is not None and cur[0] == oid:
                flat = self.store.flatten(tree)
                prev = self.entry_at(self.store.commit_tree(parents[0]), path) if parents else None
                if prev is not None and prev[0] != oid:
                    flat[path] = prev
                else:
                    flat.pop(path, None)
                tree = self.store.write_tree(flat)
                changed += 1
            if tree == c["tree"] and parents == c["parents"]:
                continue
            new_id[cid] = self.store.put(COMMIT, dumps({**c, "tree": tree, "parents": parents}))
        if not changed:
            return 0
        for br, tip in list(self.refs["heads"].items()):
            self.refs["heads"][br] = new_id.get(tip, tip)
        if self.cfg.get("detached"):
            self.cfg["detached"] = new_id.get(self.cfg["detached"], self.cfg["detached"])
        self.save()
        return changed

    def references(self, oid: str) -> bool:
        """Есть ли объект (файл или кусок) хоть в одной версии локальных веток."""
        tips = [c for c in list(self.refs["heads"].values()) + [self.cfg.get("detached")] if c]
        commits, trees, stack = set(), set(), list(tips)
        while stack:
            cid = stack.pop()
            if cid in commits or not self.store.has(cid):
                continue
            commits.add(cid)
            c = self.read_commit(cid)
            stack.extend(c["parents"])
            tstack = [c["tree"]]
            while tstack:
                tid = tstack.pop()
                if tid in trees:
                    continue
                trees.add(tid)
                for _name, kind, cid2, _size in self.store.get_json(tid, TREE):
                    if cid2 == oid:
                        return True
                    if kind == "d":
                        tstack.append(cid2)
        return False

    def commit_changes(self, cid: str) -> list[tuple[str, str, str | None, str | None]]:
        """Изменения коммита относительно первого родителя: [(A|M|D, путь, старый id, новый id)]."""
        c = self.read_commit(cid)
        parent = c["parents"][0] if c["parents"] else None
        old = self.store.flatten(self.store.commit_tree(parent)) if parent and self.store.has(parent) else {}
        new = self.store.flatten(c["tree"])
        out = []
        for p in sorted(set(old) | set(new)):
            o, n = old.get(p, (None,))[0], new.get(p, (None,))[0]
            if o != n:
                out.append(("A" if o is None else "D" if n is None else "M", p, o, n))
        return out

    # ---- обновление рабочей папки ----------------------------------------------

    def _apply(self, old: dict, new: dict) -> None:
        """Переводит рабочую папку из состояния old в new (только отслеживаемые файлы)."""
        for p in old:
            if p not in new:
                fp = self.root / p
                if fp.exists():
                    fp.unlink()
                parent = fp.parent
                while parent != self.root and parent.exists() and not any(parent.iterdir()):
                    parent.rmdir()
                    parent = parent.parent
        for p, (oid, _) in new.items():
            if p not in old or old[p][0] != oid or not (self.root / p).exists():
                self.store.write_file(oid, self.root / p)
        self.hash_worktree(write=False)  # обновить кеш индекса

    def checkout(self, target: str, force: bool = False, create: bool = False) -> str:
        if not force and not self.status().clean:
            raise TGVCError("Есть незафиксированные изменения. Сделайте commit или используйте --force.")
        old = self.head_flat()
        if force:  # реальное состояние отслеживаемых файлов, чтобы перезаписать изменения
            wt = self.hash_worktree(False)
            old = {p: wt[p] for p in old if p in wt}
        if create:
            if target in self.refs["heads"]:
                raise TGVCError(f"Ветка {target} уже существует.")
            self.refs["heads"][target] = self.head()
            self.cfg.update(branch=target, detached=None)
            self.save()
            return f"Создана и выбрана ветка {target}"
        if target in self.refs["heads"]:
            self.cfg.update(branch=target, detached=None)
            msg = f"Выбрана ветка {target}"
        elif target in self.refs["remote"]:
            self.refs["heads"][target] = self.refs["remote"][target]
            self.cfg.update(branch=target, detached=None)
            msg = f"Создана локальная ветка {target} из Telegram"
        else:
            cid = self.resolve(target)
            self.cfg.update(branch=None, detached=cid)
            msg = f"Выбран коммит {cid[:10]} (вне ветки)"
        self.save()
        self._apply(old, self.head_flat())
        return msg

    def create_branch(self, name: str, start: str | None = None) -> None:
        if name in self.refs["heads"]:
            raise TGVCError(f"Ветка {name} уже существует.")
        cid = self.resolve(start) if start else self.head()
        if not cid:
            raise TGVCError("Нет ни одного коммита — сначала сделайте commit.")
        self.refs["heads"][name] = cid
        self.save()

    def delete_branch(self, name: str) -> None:
        if name == self.branch:
            raise TGVCError("Нельзя удалить текущую ветку.")
        if self.refs["heads"].pop(name, None) is None:
            raise TGVCError(f"Ветки {name} нет.")
        self.save()

    # ---- слияние -------------------------------------------------------------

    def merge(self, theirs: str, label: str) -> tuple[str, list[str]]:
        """Сливает коммит theirs в текущую ветку. Возвращает (описание, конфликты)."""
        if self.cfg.get("merge_head"):
            raise TGVCError("Предыдущее слияние не завершено: разрешите конфликты и сделайте commit.")
        ours = self.head()
        if ours is not None and (ours == theirs or self.is_ancestor(theirs, ours)):
            return "Уже актуально.", []  # сливать нечего — несохранённые правки в папке не мешают
        if not self.status().clean:
            raise DirtyWorktree("Есть незафиксированные изменения. Сначала сделайте commit.")
        if ours is None:
            self.set_head(theirs)
            self._apply({}, self.head_flat())
            return "Ветка установлена на " + theirs[:10], []
        if ours == theirs or self.is_ancestor(theirs, ours):
            return "Уже актуально.", []
        if self.is_ancestor(ours, theirs):
            old = self.head_flat()
            self.set_head(theirs)
            self._apply(old, self.head_flat())
            return f"Перемотка вперёд до {theirs[:10]}", []

        base = self.merge_base(ours, theirs)
        fb = self.store.flatten(self.store.commit_tree(base))
        fo = self.head_flat()
        ft = self.store.flatten(self.store.commit_tree(theirs))
        result = dict(fo)
        conflicts = []
        conflict_files: dict[str, bytes] = {}

        for p in sorted(set(fb) | set(fo) | set(ft)):
            b, o, t = (x.get(p, (None,))[0] for x in (fb, fo, ft))
            if o == t or t == b:
                continue  # без изменений у них — оставляем наше
            if o == b:
                if t is None:
                    result.pop(p, None)
                else:
                    result[p] = ft[p]
                continue
            # изменено с обеих сторон
            if o and t:
                od, td = self.store.read_file_bytes(o), self.store.read_file_bytes(t)
                bd = self.store.read_file_bytes(b) if b else b""
                if is_text(od) and is_text(td) and is_text(bd):
                    lines, n = merge_lines(
                        bd.decode().splitlines(True), od.decode().splitlines(True),
                        td.decode().splitlines(True), self.branch or "HEAD", label)
                    data = "".join(lines).encode()
                    if n:
                        conflicts.append(p)
                        conflict_files[p] = data
                    else:
                        result[p] = (self.store.put(BLOB, data), len(data))
                    continue
                conflicts.append(p)
                conflict_files[p + ".theirs"] = td  # бинарный: наш остаётся, их — рядом
                continue
            conflicts.append(p)  # удалено с одной стороны, изменено с другой
            if t and not o:
                result[p] = ft[p]

        self._apply(fo, result)
        if not conflicts:
            cid = self.store.put(COMMIT, dumps({
                "tree": self.store.write_tree(result), "parents": [ours, theirs],
                "author": self.author(), "message": f"Слияние {label} в {self.branch or 'HEAD'}",
                "time": int(time.time()),
            }))
            self.set_head(cid)
            return f"Слияние выполнено: {cid[:10]}", []
        for p, data in conflict_files.items():
            fp = self.root / p
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_bytes(data)
        self.cfg["merge_head"] = theirs
        self.save()
        return "Слияние с конфликтами", conflicts
