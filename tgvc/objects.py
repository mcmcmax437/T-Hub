"""Объектное хранилище, адресуемое по содержимому.

Каждый объект — это байт типа + полезная нагрузка. Идентификатор объекта —
SHA-256 от этих байтов, поэтому одинаковое содержимое хранится один раз.

Типы объектов:
  B — блоб: содержимое небольшого файла (или кусок большого);
  L — большой файл: JSON со списком кусков (каждый кусок — блоб);
  T — дерево: JSON-список записей папки [имя, "f"|"d", id, размер];
  C — коммит: JSON {tree, parents, author, message, time}.
"""

import hashlib
import json
import os
from pathlib import Path

import zstandard

from .errors import MissingObject, TGVCError

BLOB, LARGE, TREE, COMMIT = b"B", b"L", b"T", b"C"
CHUNK_SIZE = 16 * 1024 * 1024  # максимальный размер куска большого файла (FastCDC)


def core():
    """Rust-ядро tgvc._core (собирается maturin из папки rust/)."""
    try:
        from . import _core
    except ImportError:
        raise TGVCError(
            "Быстрое ядро T-Hub (Rust) не собрано. Выполните в корне проекта: "
            ".venv\\Scripts\\maturin develop --release") from None
    return _core

_cctx = zstandard.ZstdCompressor(level=6)
_dctx = zstandard.ZstdDecompressor()


def compress(data: bytes) -> bytes:
    return _cctx.compress(data)


def decompress(data: bytes) -> bytes:
    return _dctx.decompress(data, max_output_size=CHUNK_SIZE * 64 + 1024 * 1024 * 512)


def object_id(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def dumps(obj) -> bytes:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")


class ObjectStore:
    """Локальное хранилище объектов: <root>/xx/yyyy… (сжато zstd, не зашифровано)."""

    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, oid: str) -> Path:
        return self.root / oid[:2] / oid[2:]

    def has(self, oid: str) -> bool:
        return self._path(oid).exists()

    def put_raw(self, raw: bytes, oid: str | None = None) -> str:
        real = object_id(raw)
        if oid is not None and oid != real:
            raise TGVCError(f"Объект {oid[:12]} повреждён (хеш не совпадает).")
        p = self._path(real)
        if not p.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_name(p.name + ".tmp")
            with open(tmp, "wb") as f:
                f.write(compress(raw))
            os.replace(tmp, p)
        return real

    def put(self, otype: bytes, payload: bytes) -> str:
        return self.put_raw(otype + payload)

    def get_raw(self, oid: str) -> bytes:
        try:
            with open(self._path(oid), "rb") as f:
                return decompress(f.read())
        except FileNotFoundError:
            raise MissingObject(f"Объект {oid[:12]} отсутствует локально.") from None

    def get(self, oid: str) -> tuple[bytes, bytes]:
        raw = self.get_raw(oid)
        return raw[:1], raw[1:]

    def get_json(self, oid: str, expected: bytes):
        t, payload = self.get(oid)
        if t != expected:
            raise TGVCError(f"Объект {oid[:12]} имеет тип {t!r}, ожидался {expected!r}.")
        return json.loads(payload)

    # ---- файлы -------------------------------------------------------------

    def hash_files(self, root: Path, rel_paths: list[str], write: bool) -> list[tuple[str, int]]:
        """[(id, размер)] для файлов; при write=True их объекты сохраняются.

        Работает в Rust-ядре на всех ядрах процессора. Файлы больше 4 МБ
        режутся по содержимому (FastCDC: куски 1–16 МБ, в среднем 4 МБ).
        """
        if not rel_paths:
            return []
        return core().hash_files(str(root), list(rel_paths), str(self.root) if write else None)

    def hash_file(self, path: Path, write: bool) -> tuple[str, int]:
        path = Path(path)
        return self.hash_files(path.parent, [path.name], write)[0]

    def write_file(self, oid: str, dest: Path) -> None:
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(dest.name + ".tgvc-tmp")
        t, payload = self.get(oid)
        with open(tmp, "wb") as f:
            if t == BLOB:
                f.write(payload)
            elif t == LARGE:
                for cid in json.loads(payload)["chunks"]:
                    ct, data = self.get(cid)
                    f.write(data)
            else:
                raise TGVCError(f"Объект {oid[:12]} не является файлом.")
        os.replace(tmp, dest)

    def read_file_bytes(self, oid: str) -> bytes:
        t, payload = self.get(oid)
        if t == BLOB:
            return payload
        if t == LARGE:
            return b"".join(self.get(c)[1] for c in json.loads(payload)["chunks"])
        raise TGVCError(f"Объект {oid[:12]} не является файлом.")

    # ---- деревья -----------------------------------------------------------

    def write_tree(self, flat: dict[str, tuple[str, int]]) -> str:
        """flat: {'папка/файл.txt': (id, размер)} → id корневого дерева."""
        root: dict = {}
        for path, (oid, size) in flat.items():
            node = root
            parts = path.split("/")
            for part in parts[:-1]:
                node = node.setdefault(part, {})
            node[parts[-1]] = (oid, size)

        def build(node: dict) -> tuple[str, int]:
            entries = []
            total = 0
            for name in sorted(node):
                val = node[name]
                if isinstance(val, dict):
                    tid, sz = build(val)
                    entries.append([name, "d", tid, sz])
                else:
                    entries.append([name, "f", val[0], val[1]])
                    sz = val[1]
                total += sz
            return self.put(TREE, dumps(entries)), total

        return build(root)[0]

    def flatten(self, tree_id: str | None, prefix: str = "") -> dict[str, tuple[str, int]]:
        out: dict[str, tuple[str, int]] = {}
        if not tree_id:
            return out
        for name, kind, oid, size in self.get_json(tree_id, TREE):
            path = prefix + name
            if kind == "d":
                out.update(self.flatten(oid, path + "/"))
            else:
                out[path] = (oid, size)
        return out

    def commit_tree(self, commit_id: str | None) -> str | None:
        if not commit_id:
            return None
        return self.get_json(commit_id, COMMIT)["tree"]
