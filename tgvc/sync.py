"""Синхронизация с «Избранным»: push / fetch / pull / clone / get.

Состояние проекта в Telegram — одно сообщение-«голова» (#tgvc_head) с
зашифрованным файлом:
  {project_id, name, version, default_branch,
   refs: {ветка: коммит},
   packs: [{msg, size, idx_off, idx_len, count}]}
При каждом push в «Избранное» добавляются новые пакеты, а файл в «голове»
заменяется.

Проект без шифрования (key: plain в подписи «головы»): голова и пакеты не
зашифрованы, а каждый файл отправляется отдельным обычным документом с настоящим
именем — его видно в «Избранном». Где лежит файл, записано в head["files"]:
{id объекта: [сообщение, "B" | "L"]}. Режим проекта выбирается при первой
отправке и дальше не меняется. Поле version в подписи защищает от одновременной записи с двух
компьютеров: если версия изменилась, push отклоняется.
"""

import json
import os
import shutil
import tempfile
import threading
import time
from collections import defaultdict
from pathlib import Path
from typing import Callable

from . import FORMAT_VERSION, config, telemetry
from .crypto import PLAIN, Cipher
from .errors import MissingObject, RemoteConflict, TGVCError
from .objects import BLOB, COMMIT, LARGE, TREE, ObjectStore, compress, decompress, object_id
from .pack import MAX_PACK_SIZE, PLAIN_MAGIC, decode_index, open_objects, write_pack
from .remote.base import TAG, TAG_FILE, TAG_HEAD, TAG_PACK, Remote, caption_fields
from .repo import Repo

Log = Callable[[str], None]
GAP = 512 * 1024            # объединять соседние диапазоны, если разрыв меньше
MAX_RANGE = 64 * 1024 * 1024  # максимальный размер одного range-запроса


def _progress_printer(label: str):
    state = {"last": -1}

    def cb(cur: int, total: int):
        pct = int(cur * 100 / total) if total else 100
        if pct != state["last"]:
            state["last"] = pct
            print(f"\r  {label}: {pct}% ({cur / 1048576:.1f} / {total / 1048576:.1f} МБ)", end="", flush=True)
            if pct >= 100:
                print()
    return cb


# Фабрика обработчиков прогресса: label -> callback(cur, total).
# Графический интерфейс подменяет её, чтобы показывать полосу прогресса.
progress_factory = _progress_printer

# Очередь отправки: push сообщает, сколько файлов уже ушло и какие ещё остались.
# status = {"project", "done", "total", "remaining": [(путь, размер)], "current": путь | None}
# Графический интерфейс подменяет обработчик, чтобы показать список оставшихся файлов.
queue_listener: Callable[[dict], None] | None = None

# Отмена отправки (кнопка в очереди). Проверяется между файлами и в обработчике прогресса.
cancel_event = threading.Event()
CHECKPOINT_EVERY = 30.0  # с — как часто сохранять уже отправленное, чтобы обрыв не стоил всего


class PushCancelled(TGVCError):
    """Отправка остановлена пользователем; уже отправленное сохранено."""


# ---- список проектов ------------------------------------------------------------

def list_projects(remote: Remote) -> list[dict]:
    out = []
    for m in remote.search(TAG_HEAD):
        f = caption_fields(m.text)
        if "id" in f:
            out.append({"msg": m.id, "name": f.get("project", "?"), "id": f["id"],
                        "version": int(f.get("version", 0)), "size": m.size,
                        "encrypted": f.get("key") != PLAIN.fingerprint})
    return out


def find_project(remote: Remote, query: str) -> dict:
    projects = list_projects(remote)
    hits = [p for p in projects if p["id"] == query] or [p for p in projects if p["name"] == query]
    if not hits:
        raise TGVCError(f"Проект «{query}» не найден в «Избранном». Список: tgvc projects")
    if len(hits) > 1:
        ids = ", ".join(p["id"] for p in hits)
        raise TGVCError(f"Несколько проектов с именем «{query}». Укажите id: {ids}")
    return hits[0]


# ---- удалённый проект -----------------------------------------------------------

class RemoteProject:
    def __init__(self, remote: Remote, cipher: Cipher, project_id: str, name: str,
                 head_msg: int | None, log: Log = print):
        self.remote = remote
        self.cipher = cipher
        self.project_id = project_id
        self.name = name
        self.head_msg = head_msg
        self.head: dict | None = None
        self.log = log
        self._loc: dict | None = None

    def _aad(self) -> bytes:
        return b"head:" + self.project_id.encode()

    def load(self) -> dict | None:
        self._loc = None
        if self.head_msg is None:
            self.head = None
            return None
        msg = self.remote.get(self.head_msg)
        if msg is None:
            raise TGVCError("Сообщение проекта в «Избранном» не найдено — возможно, оно удалено.")
        self.cipher = self._cipher_for(caption_fields(msg.text).get("key", ""))
        data = self.remote.read_range(self.head_msg, 0, msg.size)
        head = json.loads(decompress(self.cipher.decrypt(data, self._aad())))
        if head["project_id"] != self.project_id:
            raise TGVCError("Сообщение-голова принадлежит другому проекту.")
        if head.get("format", 1) > FORMAT_VERSION:
            raise TGVCError("Проект создан более новой версией T-Hub. Обновите программу.")
        self.head = head
        return head

    def _cipher_for(self, key: str):
        """Режим уже отправленного проекта задаёт его «голова», а не текущая настройка."""
        if key == PLAIN.fingerprint:
            return PLAIN
        cipher = self.cipher
        if cipher.plain:  # шифрование выключено, но проект зашифрован — нужен сохранённый ключ
            from .keys import stored_cipher
            cipher = stored_cipher()
            if cipher is None:
                raise TGVCError(f"Проект «{self.name}» зашифрован. Чтобы открыть его, включите "
                                "шифрование в настройках и введите пароль T-Hub.")
        if key and cipher.fingerprint and key != cipher.fingerprint:
            raise TGVCError("Проект зашифрован другим ключом (другой пароль T-Hub).")
        return cipher

    @property
    def plain(self) -> bool:
        return self.cipher.plain

    def new_head(self, default_branch: str) -> dict:
        return {"format": FORMAT_VERSION, "project_id": self.project_id, "name": self.name,
                "version": 0, "default_branch": default_branch, "refs": {}, "packs": []}

    def save_head(self, head: dict) -> None:
        caption = (f"{TAG} {TAG_HEAD}\n"
                   f"project: {self.name}\n"
                   f"id: {self.project_id}\n"
                   f"version: {head['version']}\n"
                   f"key: {self.cipher.fingerprint}\n"
                   f"Служебное сообщение T-Hub (состояние проекта). Не удаляйте его.")
        data = self.cipher.encrypt(compress(json.dumps(head).encode()), self._aad())
        filename = f"{self.name}.{self.project_id}.head.tgvc"
        if self.head_msg is None:
            self.head_msg = self.remote.send_bytes(data, filename, caption)
        else:
            msg = self.remote.get(self.head_msg)
            if msg is None:
                raise TGVCError("Сообщение проекта в «Избранном» удалено.")
            current = int(caption_fields(msg.text).get("version", -1))
            if current != head["version"] - 1:
                raise RemoteConflict(
                    "Проект в Telegram изменился с другого устройства. Выполните tgvc pull и повторите push.")
            self.remote.replace_file(self.head_msg, data, filename, caption)
        self.head = head
        self._loc = None

    # ---- индекс объектов ---------------------------------------------------------

    def _index_cache(self, msg: int) -> Path:
        return config.cache_dir() / "packidx" / f"{self.project_id}-{msg}.json"

    def pack_cipher(self, pack: dict):
        """Режим конкретного пакета. В проекте без шифрования пакет мог быть записан зашифрованным
        (так отправляли версии до 0.3.1 при включённом шифровании) — режим виден по заголовку пакета."""
        if not self.plain:
            return self.cipher
        cache = self._pack_modes = getattr(self, "_pack_modes", {})
        msg = pack["msg"]
        if msg not in cache:
            p = config.cache_dir() / "packidx" / f"{self.project_id}-{msg}.mode.json"
            mode = (config.read_json(p) or {}).get("mode")
            if mode is None:
                magic = self.remote.read_range(msg, 0, len(PLAIN_MAGIC))
                mode = "plain" if magic == PLAIN_MAGIC else "enc"
                config.write_json(p, {"mode": mode})
            cache[msg] = mode
        if cache[msg] == "plain":
            return PLAIN
        from .keys import stored_cipher
        cipher = stored_cipher()
        if cipher is None:
            raise TGVCError(f"Часть версий проекта «{self.name}» отправлена зашифрованной. Чтобы скачать их, "
                            "включите шифрование в настройках и введите пароль T-Hub.")
        return cipher

    def pack_index(self, pack: dict) -> dict:
        p = self._index_cache(pack["msg"])
        idx = config.read_json(p)
        if idx is None:
            idx = decode_index(self.pack_cipher(pack),
                               self.remote.read_range(pack["msg"], pack["idx_off"], pack["idx_len"]))
            config.write_json(p, idx)
        return idx

    def files(self) -> dict[str, list]:
        """Файлы, отправленные отдельными документами (проект без шифрования)."""
        return (self.head or {}).get("files", {})

    def locations(self) -> dict[str, tuple[int, int, int]]:
        if self._loc is None:
            loc = {}
            for pack in (self.head or {}).get("packs", []):
                for oid, (off, ln) in self.pack_index(pack).items():
                    loc[oid] = (pack["msg"], off, ln)
            self._loc = loc
        return self._loc

    # ---- скачивание объектов -----------------------------------------------------

    def fetch(self, ids: list[str], sink: Callable[[str, bytes], None],
              store: ObjectStore | None = None) -> None:
        """Скачивает объекты. Если задан store, блобы сразу сохраняются в него
        (в Rust, параллельно), а sink получает только остальные объекты."""
        if not ids:
            return
        store_root = str(store.root) if store is not None else None
        docs = self.files()
        if docs:
            for oid in [i for i in dict.fromkeys(ids) if i in docs]:
                self._fetch_document(oid, *docs[oid], store, sink)
            ids = [i for i in ids if i not in docs]
            if not ids:
                return

        packs = {p["msg"]: p for p in self.head["packs"]}
        sizes = {m: p["size"] for m, p in packs.items()}
        loc = self.locations()
        by_pack = defaultdict(list)
        for oid in dict.fromkeys(ids):
            if oid not in loc:
                raise MissingObject(f"Объект {oid[:12]} отсутствует в Telegram — данные проекта повреждены.")
            msg, off, ln = loc[oid]
            by_pack[msg].append((off, ln, oid))

        for msg, items in by_pack.items():
            cipher = self.pack_cipher(packs[msg])

            def emit(batch: list[tuple[str, bytes]], cipher=cipher):
                for (oid, _), raw in zip(batch, open_objects(cipher, batch, store_root)):
                    if raw is not None:
                        sink(oid, raw)
            items.sort()
            need = sum(i[1] for i in items)
            if sizes[msg] > 8 * 1024 * 1024 and need > 0.6 * sizes[msg]:
                # почти весь пакет нужен — выгоднее скачать целиком
                fd, tmp = tempfile.mkstemp(suffix=".tgvc")
                os.close(fd)
                try:
                    self.remote.download(msg, tmp, progress_factory("скачивание пакета"))
                    with open(tmp, "rb") as f:
                        batch, batch_bytes = [], 0
                        for off, ln, oid in items:
                            f.seek(off)
                            batch.append((oid, f.read(ln)))
                            batch_bytes += ln
                            if batch_bytes >= 256 * 1024 * 1024:  # ограничение памяти
                                emit(batch)
                                batch, batch_bytes = [], 0
                        emit(batch)
                finally:
                    os.remove(tmp)
                continue
            group: list = []
            for item in items + [None]:
                if item is not None and group:
                    start = group[0][0]
                    end = group[-1][0] + group[-1][1]
                    if item[0] - end <= GAP and item[0] + item[1] - start <= MAX_RANGE:
                        group.append(item)
                        continue
                if group:
                    start = group[0][0]
                    end = max(o + l for o, l, _ in group)
                    data = self.remote.read_range(msg, start, end - start)
                    emit([(oid, data[off - start: off - start + ln]) for off, ln, oid in group])
                group = [item] if item is not None else []

    def _fetch_document(self, oid: str, msg: int, kind: str, store: ObjectStore | None,
                        sink: Callable[[str, bytes], None]) -> None:
        """Скачивает файл, отправленный обычным документом, и кладёт его объекты в хранилище."""
        tmpdir = tempfile.mkdtemp(prefix="tgvc-")
        tmp = os.path.join(tmpdir, "file")
        try:
            self.remote.download(msg, tmp, progress_factory("скачивание файла"))
            if kind == "L":  # большой файл режется так же, как при сохранении версии
                if store is None:
                    raise TGVCError("Для большого файла нужно локальное хранилище.")
                got = store.hash_files(Path(tmpdir), ["file"], True)[0][0]
                if got != oid:
                    raise TGVCError(f"Файл {oid[:12]} в «Избранном» изменён или повреждён.")
                return
            with open(tmp, "rb") as f:
                raw = BLOB + f.read()
            if store is not None:
                store.put_raw(raw, oid)  # проверяет хеш
            else:
                if object_id(raw) != oid:
                    raise TGVCError(f"Файл {oid[:12]} в «Избранном» изменён или повреждён.")
                sink(oid, raw)
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    def fetch_many(self, ids: list[str]) -> dict[str, bytes]:
        out: dict[str, bytes] = {}
        self.fetch(ids, out.__setitem__)
        return out


# ---- полнота данных -------------------------------------------------------------
# Правило: если объект есть в локальном хранилище, то есть и всё, на что он
# ссылается. Поэтому родительские объекты сохраняются после дочерних.

def ensure_files(rp: RemoteProject, store: ObjectStore, files: list[str]) -> None:
    files = [f for f in dict.fromkeys(files) if not store.has(f)]
    larges: list[tuple[str, bytes]] = []

    def sink(oid, raw):  # блобы сохраняет Rust-ядро, сюда приходят только списки кусков
        if raw[:1] == LARGE:
            larges.append((oid, raw))
        else:
            store.put_raw(raw, oid)

    rp.fetch(files, sink, store)
    chunks = [c for _, raw in larges for c in json.loads(raw[1:])["chunks"] if not store.has(c)]
    rp.fetch(list(dict.fromkeys(chunks)), lambda o, r: store.put_raw(r, o), store)
    for oid, raw in larges:
        store.put_raw(raw, oid)


def ensure_trees(rp: RemoteProject, store: ObjectStore, roots: list[str]) -> None:
    frontier = [t for t in dict.fromkeys(roots) if t and not store.has(t)]
    seen = set(frontier)
    held: list[tuple[str, bytes]] = []
    files: list[str] = []
    while frontier:
        got = rp.fetch_many(frontier)
        nxt = []
        for oid in frontier:
            raw = got[oid]
            if raw[:1] != TREE:
                raise TGVCError(f"Объект {oid[:12]} должен быть деревом.")
            held.append((oid, raw))
            for _name, kind, cid, _size in json.loads(raw[1:]):
                if cid in seen or store.has(cid):
                    continue
                seen.add(cid)
                (nxt if kind == "d" else files).append(cid)
        frontier = nxt
    ensure_files(rp, store, files)
    for oid, raw in reversed(held):
        store.put_raw(raw, oid)


def ensure_commits(rp: RemoteProject, store: ObjectStore, tips: list[str]) -> int:
    frontier = [c for c in dict.fromkeys(tips) if c and not store.has(c)]
    seen = set(frontier)
    held: list[tuple[str, bytes]] = []
    trees: list[str] = []
    while frontier:
        got = rp.fetch_many(frontier)
        nxt = []
        for oid in frontier:
            raw = got[oid]
            if raw[:1] != COMMIT:
                raise TGVCError(f"Объект {oid[:12]} должен быть коммитом.")
            held.append((oid, raw))
            c = json.loads(raw[1:])
            trees.append(c["tree"])
            for p in c["parents"]:
                if p not in seen and not store.has(p):
                    seen.add(p)
                    nxt.append(p)
        frontier = nxt
    ensure_trees(rp, store, trees)
    for oid, raw in reversed(held):
        store.put_raw(raw, oid)
    return len(held)


# ---- операции над репозиторием -----------------------------------------------------

def remote_for(repo: Repo, remote: Remote, cipher: Cipher, log: Log = print) -> RemoteProject:
    return RemoteProject(remote, cipher, repo.cfg["project_id"], repo.cfg["name"],
                         repo.cfg.get("head_msg"), log)


def push(repo: Repo, remote: Remote, cipher: Cipher, branches: list[str] | None = None,
         log: Log = print, force: bool = False, forget: tuple[str, ...] = ()) -> str:
    """Отправляет ветки в «Избранное».

    force — перезаписать ветку, если история переписана локально (удаление версии файла).
    Перезапись разрешена, только если в Telegram ветка не менялась с последней синхронизации.
    forget — объекты, которых больше нет в истории: их документы (проект без шифрования)
    удаляются из «Избранного», если ни одна другая ветка в Telegram на них не ссылается.
    """
    rp = remote_for(repo, remote, cipher, log)
    head = rp.load() or rp.new_head(repo.branch or "main")
    branches = branches or ([repo.branch] if repo.branch else [])
    if not branches:
        raise TGVCError("Вы не на ветке. Укажите ветку: tgvc push <ветка>")

    store = repo.store
    updates = {}
    for br in branches:
        tip = repo.refs["heads"].get(br)
        if not tip:
            raise TGVCError(f"Локальной ветки {br} нет или в ней нет коммитов.")
        rtip = head["refs"].get(br)
        if rtip == tip:
            continue
        rewritten = force and rtip == repo.refs["remote"].get(br)
        if rtip and not rewritten and not (store.has(rtip) and repo.is_ancestor(rtip, tip)):
            raise TGVCError(f"В Telegram в ветке {br} есть коммиты, которых нет у вас. Выполните tgvc pull.")
        updates[br] = tip
    if not updates:
        return "Всё актуально, отправлять нечего."

    rloc = rp.locations()
    rdocs = rp.files()
    # Порядок отправки: сначала содержимое файлов, потом списки кусков, папки и версии
    # (дочерние объекты раньше родительских). Тогда любая сохранённая часть отправки целостна:
    # если объект уже в Telegram, то и всё, на что он ссылается, — тоже. Это позволяет
    # продолжить оборванную отправку, пропуская уже отправленное.
    leaves: list[str] = []   # блобы и куски больших файлов
    larges: list[str] = []   # списки кусков больших файлов
    trees: list[str] = []    # папки, вложенные раньше внешних
    docs: list[tuple[str, str, str]] = []  # без шифрования: (id, путь, "B" | "L") — обычные документы
    seen: set[str] = set()
    path_of: dict[str, str] = {}   # объект с содержимым файла (или кусок) → путь файла
    size_of: dict[str, int] = {}   # путь → размер

    def walk_file(oid, path):
        if oid in rloc or oid in rdocs or oid in seen:
            return
        seen.add(oid)
        path_of[oid] = path
        t, payload = store.get(oid)
        if rp.plain and t == BLOB:
            docs.append((oid, path, "B"))
        elif rp.plain and t == LARGE and json.loads(payload)["size"] <= MAX_PACK_SIZE:
            docs.append((oid, path, "L"))
        elif t == LARGE:
            for c in json.loads(payload)["chunks"]:
                if c not in rloc and c not in seen:
                    seen.add(c)
                    path_of[c] = path
                    leaves.append(c)
            larges.append(oid)
        else:
            leaves.append(oid)

    def walk_tree(tid, prefix=""):
        if tid in rloc or tid in seen:
            return
        seen.add(tid)
        for name, kind, cid, size in store.get_json(tid, TREE):
            if kind == "d":
                walk_tree(cid, prefix + name + "/")
            else:
                size_of.setdefault(prefix + name, size)
                walk_file(cid, prefix + name)
        trees.append(tid)

    # новые версии в порядке «родители раньше детей»
    parents_of: dict[str, list[str]] = {}
    stack = list(updates.values())
    while stack:
        cid = stack.pop()
        if cid in rloc or cid in parents_of:
            continue
        parents_of[cid] = [p for p in store.get_json(cid, COMMIT)["parents"] if p not in rloc]
        stack.extend(parents_of[cid])
    commits: list[str] = []
    done_c: set[str] = set()
    for tip in updates.values():
        work = [(tip, False)]
        while work:
            cid, expanded = work.pop()
            if cid in done_c or cid not in parents_of:
                continue
            if expanded:
                done_c.add(cid)
                commits.append(cid)
            else:
                work.append((cid, True))
                work.extend((p, False) for p in parents_of[cid] if p not in done_c)
    for cid in commits:
        walk_tree(store.get_json(cid, COMMIT)["tree"])

    new_packs: list[dict] = []
    new_docs: dict[str, list] = {}
    objects = leaves + larges + trees + commits
    log(f"Новых объектов: {len(objects) + len(docs)}")
    all_paths = list(dict.fromkeys([p for _, p, _ in docs] + [path_of[o] for o in objects if o in path_of]))
    doc_paths = [p for _, p, _ in docs]
    doc_set = set(doc_paths)
    last = {"t": 0.0, "from": -1, "obj": []}

    def report(docs_left: int, objects_from: int, current: str | None = None):
        """Не чаще 4 раз в секунду (и всегда в конце), чтобы тысячи файлов не тормозили отправку."""
        if queue_listener is None:
            return
        now = time.monotonic()
        final = docs_left == 0 and objects_from >= len(objects)
        if not final and now - last["t"] < 0.25:
            return
        last["t"] = now
        if last["from"] != objects_from:  # пути файлов, чьи объекты ещё в очереди пакетов
            last["from"] = objects_from
            last["obj"] = list(dict.fromkeys(path_of[o] for o in objects[objects_from:] if o in path_of))
        left = doc_paths[len(docs) - docs_left:] + [p for p in last["obj"] if p not in doc_set]
        queue_listener({"project": repo.cfg["name"], "done": len(all_paths) - len(left),
                        "total": len(all_paths), "remaining": [(p, size_of.get(p, 0)) for p in left],
                        "current": current})

    saved = {"t": time.monotonic()}

    def checkpoint(force: bool = False):
        """Сохранить уже отправленное в «голову» проекта (ветки не меняются).

        При обрыве или отмене следующая отправка продолжит с этого места — с любого компьютера.
        """
        nonlocal head, rdocs
        if not new_docs and not new_packs:
            return
        if not force and time.monotonic() - saved["t"] < CHECKPOINT_EVERY:
            return
        h = dict(head)
        h["packs"] = head["packs"] + new_packs
        if new_docs or rdocs:
            h["files"] = {**rdocs, **new_docs}
        h["version"] = head["version"] + 1
        h["updated"] = int(time.time())
        rp.save_head(h)
        head, rdocs = h, h.get("files", {})
        new_packs.clear()
        new_docs.clear()
        saved["t"] = time.monotonic()
        repo.cfg["head_msg"] = rp.head_msg
        repo.save()

    def check_cancel():
        if cancel_event.is_set():
            raise PushCancelled("Отправка остановлена. Уже отправленные файлы сохранены — "
                                "следующая отправка продолжится с этого места.")

    cancel_event.clear()
    tmpdir = tempfile.mkdtemp(prefix="tgvc-")
    try:
        for n_doc, (oid, path, kind) in enumerate(docs):  # файлы — обычными документами, их видно в «Избранном»
            check_cancel()
            report(len(docs) - n_doc, 0, path)
            name = path.rsplit("/", 1)[-1]
            tmp = os.path.join(tmpdir, "doc")
            store.write_file(oid, Path(tmp))
            caption = (f"📄 {path}\n{TAG} {TAG_FILE}\nproject: {repo.cfg['name']}\nid: {repo.cfg['project_id']}\n"
                       f"path: {path}\nobject: {oid}")
            msg = remote.send_file(tmp, name, caption, progress_factory(f"загрузка файла {name}"))
            os.remove(tmp)
            new_docs[oid] = [msg, kind]
            checkpoint()
        i = 0
        while i < len(objects):
            check_cancel()
            report(0, i, None)
            n = len(head["packs"]) + len(new_packs) + 1
            path = os.path.join(tmpdir, f"pack{n}.tgvc")
            # режим задаёт проект в Telegram, а не текущая настройка шифрования
            consumed, info, index = write_pack(str(store.root), objects[i:], path, rp.cipher)
            filename = f"{repo.cfg['name']}.{repo.cfg['project_id']}.pack{n}.tgvc"
            caption = (f"{TAG} {TAG_PACK}\nproject: {repo.cfg['name']}\nid: {repo.cfg['project_id']}\n"
                       f"objects: {info['count']}\nСлужебный пакет данных T-Hub. Не удаляйте его.")
            msg = remote.send_file(path, filename, caption, progress_factory(f"загрузка пакета {n}"))
            i += consumed
            os.remove(path)
            config.write_json(rp._index_cache(msg), index)
            new_packs.append({"msg": msg, **info})
            if i < len(objects):
                checkpoint(force=True)  # пакеты большие — сохраняем каждый
        report(0, len(objects), None)
    except BaseException:
        try:  # сохранить отправленное; если нет связи — останется прошлая точка сохранения
            checkpoint(force=True)
        except Exception:  # noqa: BLE001
            pass
        raise
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

    head = dict(head)
    head["packs"] = head["packs"] + new_packs
    if new_docs or rdocs:
        head["files"] = {**rdocs, **new_docs}
    to_delete: list[int] = []
    if forget and all(b in updates or head["refs"][b] == repo.refs["heads"].get(b) for b in head["refs"]):
        docs_map = dict(head.get("files", {}))
        to_delete = [docs_map.pop(o)[0] for o in forget if o in docs_map]
        if to_delete:
            head["files"] = docs_map
    head["refs"] = {**head["refs"], **updates}
    head["version"] = head["version"] + 1
    head["updated"] = int(time.time())
    rp.save_head(head)
    if to_delete:
        try:
            remote.delete_messages(to_delete)
        except Exception:  # noqa: BLE001 — история уже без них; документы останутся лишь в «Избранном»
            pass

    repo.cfg["head_msg"] = rp.head_msg
    repo.refs["remote"] = dict(head["refs"])
    repo.save()
    telemetry.track("push", size=telemetry.bucket_bytes(sum(size_of.values())),
                    files=telemetry.bucket_count(len(size_of)), mode="plain" if rp.plain else "enc",
                    rewrite=bool(force))
    return "Отправлено: " + ", ".join(f"{b} → {c[:10]}" for b, c in updates.items())


def fetch(repo: Repo, remote: Remote, cipher: Cipher, log: Log = print) -> RemoteProject | None:
    rp = remote_for(repo, remote, cipher, log)
    head = rp.load()
    if head is None:
        return None
    n = ensure_commits(rp, repo.store, list(head["refs"].values()))
    repo.refs["remote"] = dict(head["refs"])
    repo.save()
    if n:
        log(f"Получено новых коммитов: {n}")
    return rp


def pull(repo: Repo, remote: Remote, cipher: Cipher, log: Log = print) -> tuple[str, list[str]]:
    if not repo.branch:
        raise TGVCError("Вы не на ветке. Выберите ветку: tgvc checkout <ветка>")
    prev = repo.refs["remote"].get(repo.branch)
    rp = fetch(repo, remote, cipher, log)
    if rp is None:
        return "Проект ещё не отправлен в Telegram (сделайте push).", []
    tip = rp.head["refs"].get(repo.branch)
    if not tip:
        return f"Ветки {repo.branch} в Telegram нет.", []
    local = repo.head()
    if prev and local == prev and tip != local and not repo.is_ancestor(local, tip):
        # историю в Telegram переписали с другого компьютера (удалили версии файлов), а здесь
        # новых версий нет — просто переходим на новую историю
        if not repo.status().clean:
            raise TGVCError("История проекта в Telegram изменена (удалены версии файлов). "
                            "Сначала сохраните изменения в папке проекта, затем получите обновления.")
        old = repo.head_flat()
        repo.set_head(tip)
        repo._apply(old, repo.head_flat())
        return "История проекта обновлена: на другом компьютере удалены версии файлов.", []
    res = repo.merge(tip, f"telegram/{repo.branch}")
    telemetry.track("pull", conflicts=bool(res[1]))
    return res


def clone(remote: Remote, cipher: Cipher, query: str, dest: Path | None,
          branch: str | None = None, log: Log = print) -> Repo:
    info = find_project(remote, query)
    dest = Path(dest or info["name"])
    if dest.exists() and any(dest.iterdir()):
        raise TGVCError(f"Папка {dest} не пуста.")
    rp = RemoteProject(remote, cipher, info["id"], info["name"], info["msg"], log)
    head = rp.load()
    branch = branch or head.get("default_branch", "main")
    if branch not in head["refs"]:
        raise TGVCError(f"Ветки {branch} нет. Есть: {', '.join(head['refs']) or '—'}")
    repo = Repo.create(dest, info["name"], project_id=info["id"], head_msg=info["msg"], branch=branch)
    log(f"Скачивание проекта «{info['name']}»…")
    ensure_commits(rp, repo.store, list(head["refs"].values()))
    repo.refs["remote"] = dict(head["refs"])
    repo.refs["heads"][branch] = head["refs"][branch]
    repo.save()
    repo._apply({}, repo.head_flat())
    telemetry.track("clone")
    return repo


def get(remote: Remote, cipher: Cipher, query: str, path: str, dest: Path,
        branch: str | None = None, log: Log = print) -> int:
    """Скачивает файл или папку проекта без создания репозитория. Возвращает число файлов."""
    info = find_project(remote, query)
    rp = RemoteProject(remote, cipher, info["id"], info["name"], info["msg"], log)
    head = rp.load()
    branch = branch or head.get("default_branch", "main")
    tip = head["refs"].get(branch) or (branch if branch in rp.locations() else None)
    if not tip:
        raise TGVCError(f"Ветка или коммит {branch} не найдены.")
    store = ObjectStore(config.cache_dir() / "objects")  # общий кеш объектов

    def load_json(oid):
        # промежуточные объекты не кладём в кеш, чтобы не нарушить правило полноты
        raw = store.get_raw(oid) if store.has(oid) else rp.fetch_many([oid])[oid]
        return json.loads(raw[1:])

    tree = load_json(tip)["tree"]
    parts = [p for p in path.replace("\\", "/").strip("/").split("/") if p]
    kind, oid = "d", tree
    for i, part in enumerate(parts):
        if kind != "d":
            raise TGVCError(f"{'/'.join(parts[:i])} — это файл, а не папка.")
        entry = next((e for e in load_json(oid) if e[0] == part), None)
        if entry is None:
            raise TGVCError(f"Путь не найден: {'/'.join(parts[:i + 1])}")
        _, kind, oid, _ = entry

    dest = Path(dest)
    if kind == "f":
        ensure_files(rp, store, [oid])
        target = dest / parts[-1] if dest.is_dir() else dest
        store.write_file(oid, target)
        return 1
    ensure_trees(rp, store, [oid])
    flat = store.flatten(oid)
    for rel, (fid, _) in flat.items():
        store.write_file(fid, dest / rel)
    return len(flat)
