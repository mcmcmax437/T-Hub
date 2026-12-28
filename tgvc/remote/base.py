"""Абстракция хранилища сообщений («Избранное»).

T-Hub требует от хранилища всего несколько операций: отправить файл с подписью,
заменить файл в сообщении, найти сообщения по метке, прочитать диапазон байтов.
Это позволяет тестировать всё локально (LocalRemote) и при желании добавить
другие бэкенды.
"""

import re
from dataclasses import dataclass
from typing import Callable

Progress = Callable[[int, int], None] | None

TAG = "#tgvc"
TAG_KEY = "#tgvc_key"
TAG_HEAD = "#tgvc_head"
TAG_PACK = "#tgvc_pack"
TAG_FILE = "#tgvc_file"  # файл проекта без шифрования (обычный документ)
TAG_STORE = "#tgvc_store"  # файл «Хранилища» (просто файл, без проекта и версий)


@dataclass
class Message:
    id: int
    text: str
    size: int = 0


def caption_fields(text: str) -> dict[str, str]:
    out = {}
    for line in (text or "").splitlines():
        m = re.match(r"^\s*([a-z_]+):\s*(.*?)\s*$", line)
        if m:
            out[m.group(1)] = m.group(2)
    return out


class Remote:
    def is_authorized(self) -> bool:
        return True

    def me(self) -> dict:
        raise NotImplementedError

    def login_ttl(self) -> int | None:
        """Через сколько дней без использования Telegram завершает вход; None — у хранилища нет входа."""
        return None

    def set_login_ttl(self, days: int) -> int | None:
        return None

    def search(self, tag: str) -> list[Message]:
        """Сообщения «Избранного», содержащие метку, новые первыми."""
        raise NotImplementedError

    def get(self, msg_id: int) -> Message | None:
        raise NotImplementedError

    def send_text(self, text: str) -> int:
        raise NotImplementedError

    def bot_messages(self, username: str, limit: int = 5) -> list[dict]:
        """Последние входящие сообщения из чата с ботом: [{"id", "text", "ts"}], новые первыми
        (код входа администратора в статистику)."""
        raise NotImplementedError

    def delete_chat_messages(self, username: str, ids: list[int]) -> None:
        raise NotImplementedError

    def send_file(self, path: str, filename: str, caption: str, progress: Progress = None) -> int:
        raise NotImplementedError

    def send_bytes(self, data: bytes, filename: str, caption: str) -> int:
        raise NotImplementedError

    def replace_file(self, msg_id: int, data: bytes, filename: str, caption: str) -> None:
        raise NotImplementedError

    def read_range(self, msg_id: int, offset: int, length: int) -> bytes:
        raise NotImplementedError

    def delete_messages(self, msg_ids: list[int]) -> None:
        raise NotImplementedError

    def download(self, msg_id: int, dest: str, progress: Progress = None) -> None:
        raise NotImplementedError

    def read_all(self, msg_id: int) -> bytes:
        msg = self.get(msg_id)
        if msg is None:
            from ..errors import TGVCError
            raise TGVCError(f"Сообщение {msg_id} не найдено в «Избранном».")
        return self.read_range(msg_id, 0, msg.size)

    def close(self) -> None:
        pass
