"""Формат пакета — одного файла в «Избранном», содержащего много объектов.

  "TGVCPK01"
  [объект]*      — каждый объект отдельно сжат (zstd) и зашифрован (AES-256-GCM,
                   nonce 12 байт + шифротекст + тег, AAD = "obj:<id>"), поэтому
                   любой объект можно скачать отдельно по смещению
  [индекс]       — зашифрованный (AAD = "index") сжатый JSON {id: [смещение, длина]}
  <Q idx_off><Q idx_len>"TGVCEND1"

Сборку и разбор пакетов выполняет Rust-ядро (rust/src/lib.rs) на всех ядрах.
Мелкие файлы попадают в пакеты пачками, поэтому «Избранное» не засоряется
тысячами сообщений и не упирается в лимиты частоты Telegram.

Без шифрования (PlainCipher) пакет устроен так же, но с меткой "TGVCPP01":
объекты лежат сжатыми zstd без шифрования, индекс — сжатый JSON. В этом режиме
в пакеты попадают только служебные объекты (версии, папки), а сами файлы
отправляются отдельными документами (см. sync.push).
"""

import json
import os
import struct
from pathlib import Path

from .crypto import Cipher
from .errors import TGVCError
from .objects import ObjectStore, compress, core, decompress, object_id

PLAIN_MAGIC = b"TGVCPP01"
PACK_END = b"TGVCEND1"

MAX_PACK_SIZE = 1_500 * 1024 * 1024  # запас до лимита Telegram 2 ГБ


def write_pack(store_root: str, ids: list[str], path: str, cipher: Cipher,
               max_size: int = MAX_PACK_SIZE) -> tuple[int, dict, dict]:
    """Пишет пакет из объектов хранилища, пока он не превысит max_size.

    Возвращает (сколько объектов вошло, сведения о пакете, индекс).
    """
    if cipher.plain:
        return _write_plain_pack(store_root, ids, path, max_size)
    consumed, size, idx_off, idx_len, index_json = core().write_pack(
        str(store_root), ids, path, cipher.key, max_size)
    index = json.loads(index_json)
    info = {"size": size, "idx_off": idx_off, "idx_len": idx_len, "count": len(index)}
    return consumed, info, index


def _write_plain_pack(store_root: str, ids: list[str], path: str, max_size: int) -> tuple[int, dict, dict]:
    store = ObjectStore(Path(store_root))
    index: dict[str, list[int]] = {}
    consumed = 0
    with open(path, "wb") as out:
        out.write(PLAIN_MAGIC)
        offset = len(PLAIN_MAGIC)
        for oid in ids:
            with open(store._path(oid), "rb") as f:  # объект в хранилище уже сжат zstd
                frame = f.read()
            if consumed and offset + len(frame) > max_size:
                break
            out.write(frame)
            index[oid] = [offset, len(frame)]
            offset += len(frame)
            consumed += 1
        idx = compress(json.dumps(index, separators=(",", ":")).encode())
        out.write(idx)
        out.write(struct.pack("<QQ", offset, len(idx)) + PACK_END)
    info = {"size": os.path.getsize(path), "idx_off": offset, "idx_len": len(idx), "count": len(index)}
    return consumed, info, index


def decode_index(cipher: Cipher, data: bytes) -> dict[str, list[int]]:
    return json.loads(decompress(cipher.decrypt(data, b"index")))


def open_objects(cipher: Cipher, items: list[tuple[str, bytes]], store_root: str | None = None):
    """Расшифровка и проверка объектов (параллельно, в Rust).

    Если задан store_root, блобы сразу сохраняются и для них возвращается None.
    """
    if not items:
        return []
    if not cipher.plain:
        return core().open_objects(cipher.key, items, store_root)
    store = ObjectStore(Path(store_root)) if store_root else None
    out = []
    for oid, frame in items:
        raw = decompress(frame)
        if object_id(raw) != oid:
            raise TGVCError(f"Объект {oid[:12]} в пакете повреждён.")
        if store is not None and raw[:1] == b"B":
            store.put_raw(raw, oid)
            out.append(None)
        else:
            out.append(raw)
    return out
