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
"""

import json

from .crypto import Cipher
from .objects import core, decompress

MAX_PACK_SIZE = 1_500 * 1024 * 1024  # запас до лимита Telegram 2 ГБ


def write_pack(store_root: str, ids: list[str], path: str, cipher: Cipher,
               max_size: int = MAX_PACK_SIZE) -> tuple[int, dict, dict]:
    """Пишет пакет из объектов хранилища, пока он не превысит max_size.

    Возвращает (сколько объектов вошло, сведения о пакете, индекс).
    """
    consumed, size, idx_off, idx_len, index_json = core().write_pack(
        str(store_root), ids, path, cipher.key, max_size)
    index = json.loads(index_json)
    info = {"size": size, "idx_off": idx_off, "idx_len": idx_len, "count": len(index)}
    return consumed, info, index


def decode_index(cipher: Cipher, data: bytes) -> dict[str, list[int]]:
    return json.loads(decompress(cipher.decrypt(data, b"index")))


def open_objects(cipher: Cipher, items: list[tuple[str, bytes]], store_root: str | None = None):
    """Расшифровка и проверка объектов (параллельно, в Rust).

    Если задан store_root, блобы сразу сохраняются и для них возвращается None.
    """
    if not items:
        return []
    return core().open_objects(cipher.key, items, store_root)
