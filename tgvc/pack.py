"""Формат пакета — одного файла в «Избранном», содержащего много объектов.

  "TGVCPK01"
  [объект]*      — каждый объект отдельно сжат и зашифрован, поэтому любой
                   объект можно скачать отдельно по смещению (range-запрос)
  [индекс]       — зашифрованный JSON {id: [смещение, длина]}
  <Q idx_off><Q idx_len>"TGVCEND1"

Мелкие файлы попадают в пакеты пачками, поэтому «Избранное» не засоряется
тысячами сообщений и не упирается в лимиты частоты Telegram.
"""

import json
import os
import struct

from .crypto import Cipher
from .errors import TGVCError
from .objects import compress, decompress, object_id

MAGIC = b"TGVCPK01"
END_MAGIC = b"TGVCEND1"
FOOTER = struct.Struct("<QQ")
MAX_PACK_SIZE = 1_500 * 1024 * 1024  # запас до лимита Telegram 2 ГБ


def _aad(oid: str) -> bytes:
    return b"obj:" + oid.encode()


class PackWriter:
    def __init__(self, path: str, cipher: Cipher):
        self.path = path
        self.cipher = cipher
        self.f = open(path, "wb")
        self.f.write(MAGIC)
        self.size = len(MAGIC)
        self.index: dict[str, list[int]] = {}

    def add(self, oid: str, raw: bytes) -> None:
        if oid in self.index:
            return
        enc = self.cipher.encrypt(compress(raw), _aad(oid))
        self.index[oid] = [self.size, len(enc)]
        self.f.write(enc)
        self.size += len(enc)

    def finish(self) -> dict:
        idx = self.cipher.encrypt(compress(json.dumps(self.index).encode()), b"index")
        idx_off = self.size
        self.f.write(idx)
        self.f.write(FOOTER.pack(idx_off, len(idx)))
        self.f.write(END_MAGIC)
        self.f.close()
        self.size = os.path.getsize(self.path)
        return {"size": self.size, "idx_off": idx_off, "idx_len": len(idx), "count": len(self.index)}

    def abort(self) -> None:
        self.f.close()
        try:
            os.remove(self.path)
        except OSError:
            pass


def decode_index(cipher: Cipher, data: bytes) -> dict[str, list[int]]:
    return json.loads(decompress(cipher.decrypt(data, b"index")))


def decode_object(cipher: Cipher, oid: str, data: bytes) -> bytes:
    raw = decompress(cipher.decrypt(data, _aad(oid)))
    if object_id(raw) != oid:
        raise TGVCError(f"Объект {oid[:12]} в пакете повреждён.")
    return raw
