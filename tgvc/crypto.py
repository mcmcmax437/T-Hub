"""Шифрование: ключ выводится из пароля (scrypt), данные шифруются AES-256-GCM.

Пароль и ключ никогда не отправляются в Telegram. В «Избранном» хранится только
соль и контрольный шифротекст, по которому проверяется правильность пароля.
"""

import hashlib
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .errors import TGVCError

NONCE_SIZE = 12
VERIFY_PLAINTEXT = b"tgvc-key-check-v1"


def derive_key(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=2**15, r=8, p=1,
        maxmem=128 * 1024 * 1024, dklen=32,
    )


def key_fingerprint(salt: bytes) -> str:
    return hashlib.sha256(b"tgvc-salt" + salt).hexdigest()[:12]


class Cipher:
    plain = False

    def __init__(self, key: bytes, fingerprint: str = ""):
        self.key = key  # нужен быстрому ядру (Rust) для шифрования пакетов
        self._aes = AESGCM(key)
        self.fingerprint = fingerprint

    def encrypt(self, data: bytes, aad: bytes = b"") -> bytes:
        nonce = os.urandom(NONCE_SIZE)
        return nonce + self._aes.encrypt(nonce, data, aad)

    def decrypt(self, blob: bytes, aad: bytes = b"") -> bytes:
        try:
            return self._aes.decrypt(blob[:NONCE_SIZE], blob[NONCE_SIZE:], aad)
        except InvalidTag:
            raise TGVCError(
                "Не удалось расшифровать данные: неверный ключ или данные повреждены."
            ) from None


class PlainCipher:
    """Режим без шифрования: данные уходят в Telegram как есть (служебные — только сжатыми).

    Файлы проекта в этом режиме отправляются обычными документами с настоящими
    именами, поэтому их видно и можно открыть прямо в «Избранном».
    """
    plain = True
    key = None
    fingerprint = "plain"

    def encrypt(self, data: bytes, aad: bytes = b"") -> bytes:
        return data

    def decrypt(self, blob: bytes, aad: bytes = b"") -> bytes:
        return blob


PLAIN = PlainCipher()
