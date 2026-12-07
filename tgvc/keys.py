"""Ключ шифрования аккаунта.

В «Избранном» хранится одно текстовое сообщение #tgvc_key с солью и
контрольным шифротекстом. Ключ выводится из пароля и кешируется локально в
~/.tgvc/key.json, чтобы не спрашивать пароль на каждую операцию.
"""

import getpass
import os

from . import config
from .crypto import PLAIN, VERIFY_PLAINTEXT, Cipher, PlainCipher, derive_key, key_fingerprint
from .errors import NotLoggedIn, TGVCError
from .remote.base import TAG, TAG_KEY, Remote, caption_fields

MIN_PASSWORD = 8


def _ask(prompt: str) -> str:
    env = os.environ.get("TGVC_PASSWORD")
    if env:
        return env
    return getpass.getpass(prompt)


def find_key_record(remote: Remote) -> dict | None:
    records = remote.search(TAG_KEY)
    if not records:
        return None
    f = caption_fields(records[-1].text)  # самое старое — исходное
    return {"salt": bytes.fromhex(f["salt"]), "check": bytes.fromhex(f["check"])}


def _save(account_id, salt: bytes, key: bytes) -> Cipher:
    config.write_json(config.key_path(), {
        "account": account_id, "salt": salt.hex(), "key": key.hex(),
        "fingerprint": key_fingerprint(salt),
    })
    return Cipher(key, key_fingerprint(salt))


def unlock_key(record: dict, account_id, password: str) -> Cipher:
    """Проверяет пароль по записи из «Избранного». Неверный пароль → TGVCError."""
    key = derive_key(password, record["salt"])
    cipher = Cipher(key)
    if cipher.decrypt(record["check"], b"verify") != VERIFY_PLAINTEXT:
        raise TGVCError("Неверный пароль шифрования.")
    return _save(account_id, record["salt"], key)


def create_key(remote: Remote, account_id, password: str) -> Cipher:
    if len(password) < MIN_PASSWORD:
        raise TGVCError(f"Пароль должен быть не короче {MIN_PASSWORD} символов.")
    salt = os.urandom(16)
    key = derive_key(password, salt)
    check = Cipher(key).encrypt(VERIFY_PLAINTEXT, b"verify")
    remote.send_text(
        f"{TAG} {TAG_KEY}\n"
        f"salt: {salt.hex()}\n"
        f"check: {check.hex()}\n"
        "Служебное сообщение T-Hub (ключ шифрования). Не удаляйте его."
    )
    return _save(account_id, salt, key)


def setup_key(remote: Remote, account_id) -> Cipher:
    """Консольный сценарий: разблокировать существующий ключ или создать новый."""
    record = find_key_record(remote)
    from_env = bool(os.environ.get("TGVC_PASSWORD"))
    if record:
        for _ in range(3):
            try:
                return unlock_key(record, account_id, _ask("Пароль шифрования T-Hub: "))
            except TGVCError:
                if from_env:
                    raise TGVCError("Неверный пароль в TGVC_PASSWORD.")
                print("Неверный пароль.")
        raise TGVCError("Пароль не подошёл.")

    print("Ключ шифрования ещё не создан. Придумайте пароль — им шифруются все данные.")
    print("ВАЖНО: без этого пароля восстановить данные невозможно.")
    while True:
        p1 = _ask("Новый пароль шифрования: ")
        p2 = _ask("Повторите пароль: ")
        if p1 != p2:
            print("Пароли не совпадают.")
            continue
        try:
            return create_key(remote, account_id, p1)
        except TGVCError as e:
            if from_env:
                raise
            print(e)


def has_local_key() -> bool:
    return bool(config.read_json(config.key_path()))


def encryption_chosen() -> bool:
    """Пользователь уже ответил, шифровать ли данные (вопрос задаётся один раз)."""
    return "encryption" in config.load_config()


def encryption_on() -> bool:
    """Шифровать новые проекты. По умолчанию — да (так было до появления выбора)."""
    v = config.load_config().get("encryption", True)
    return str(v).strip().lower() not in ("false", "off", "0", "no", "нет")


def set_encryption(on: bool) -> None:
    cfg = config.load_config()
    cfg["encryption"] = bool(on)
    config.save_config(cfg)


def stored_cipher() -> Cipher | None:
    """Ключ из ~/.tgvc/key.json, если пароль шифрования уже вводили на этом компьютере."""
    data = config.read_json(config.key_path())
    if not data:
        return None
    return Cipher(bytes.fromhex(data["key"]), data["fingerprint"])


def load_cipher() -> Cipher | PlainCipher:
    """Режим для новых проектов: ключ шифрования или PLAIN, если шифрование выключено.

    Уже отправленные проекты сохраняют свой режим (см. sync.RemoteProject.load).
    """
    if not encryption_on():
        return PLAIN
    cipher = stored_cipher()
    if cipher is None:
        raise NotLoggedIn("Ключ шифрования не настроен. Выполните: tgvc login")
    return cipher
