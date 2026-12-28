"""Бэкенд «Избранное» Telegram через клиентский API (MTProto, Telethon)."""

import asyncio
import io
import os
import time

from telethon.errors import AuthKeyError, AuthKeyNotFound, FileReferenceExpiredError, UnauthorizedError
from telethon.sync import TelegramClient
from telethon.tl.functions.account import GetAuthorizationsRequest, SetAuthorizationTTLRequest
from telethon.tl.functions.help import GetConfigRequest
from telethon.tl.functions.updates import GetStateRequest
from telethon.tl.types import DocumentAttributeFilename

from .. import __version__
from ..errors import NotLoggedIn, SessionLost, TGVCError
from .base import Message, Progress, Remote

ME = "me"  # «Избранное» — это диалог пользователя с самим собой
ANSWER_TIMEOUT = 12  # с, на проверку входа
RANGE_REQUEST = 128 * 1024  # кратно 4 КБ и делит 1 МБ — требования upload.getFile


class TelegramRemote(Remote):
    def __init__(self, api_id: int, api_hash: str, session: str, interactive_login: bool = False,
                 require_auth: bool = True):
        self._new_client = lambda where: TelegramClient(where, api_id, api_hash, flood_sleep_threshold=600,
                                                        device_model="T-Hub", app_version=__version__)
        self._session = session
        self.client = self._new_client(session)
        self._cache: dict[int, object] = {}
        self._phone = self._code_hash = None
        if interactive_login:
            # Telethon сам спросит номер телефона, код из Telegram и пароль 2FA.
            self.client.start()
        elif require_auth:
            try:
                self._check_login()
            except Exception as e:
                if getattr(e, "dead_key", False):   # проверено трижды — окну входа не ждать этого ещё раз
                    self.client.session.auth_key = None
                self._close_client()
                raise
        # для окна входа подключается is_authorized()

    # ---- пошаговый вход (для графического интерфейса) -------------------------

    def _check_login(self) -> None:
        """SessionLost — только если Telegram прямо ответил, что вход недействителен.

        client.is_user_authorized() не подходит: он считает выходом любую ошибку сервера, и временный сбой
        Telegram отправлял пользователя входить заново. Здесь такие ошибки идут наверх как «нет связи».
        """
        for attempt in range(3):
            try:
                if attempt:
                    self._reopen()
                self._connect(self.client)
                self._ask(self.client, GetStateRequest())
                return
            except (AuthKeyNotFound, asyncio.TimeoutError) as e:
                # сервер не узнал ключ: отвечает «404» или молчит. Бывает и временно — переспросить
                silent = isinstance(e, asyncio.TimeoutError)
                if attempt == 2:
                    raise SessionLost(dead_key=True) from e
                if silent and attempt == 1 and not self._server_answers():
                    raise ConnectionError("Telegram не отвечает") from e  # дело в связи, а не в ключе
                if not silent:
                    time.sleep(1 + attempt)
            except AuthKeyError as e:     # например, одна и та же сессия работала на двух компьютерах
                raise SessionLost(dead_key=True) from e
            except UnauthorizedError as e:
                raise SessionLost() from e

    def _reopen(self) -> None:
        """Чистый клиент с той же сессией: прежний мог остановиться вместе с ошибкой ключа."""
        self._close_client()
        self.client = self._new_client(self._session)

    def _close_client(self) -> None:
        try:
            self.client.disconnect()
        except Exception:  # noqa: BLE001 — Telethon повторяет здесь ошибку, из-за которой отключился
            self.client.session.close()

    # Ожидание ограничено: на незнакомый ключ сервер может не ответить совсем, и connect() ждал бы вечно.

    @staticmethod
    def _connect(client) -> None:
        async def run():
            await asyncio.wait_for(client.connect(), ANSWER_TIMEOUT)
        client.loop.run_until_complete(run())

    @staticmethod
    def _ask(client, request):
        async def run():
            limit, client.flood_sleep_threshold = client.flood_sleep_threshold, 0
            try:
                return await asyncio.wait_for(client(request), ANSWER_TIMEOUT)
            finally:
                client.flood_sleep_threshold = limit
        return client.loop.run_until_complete(run())

    def _server_answers(self) -> bool:
        """Отвечает ли Telegram по этой же сети новому ключу (временному, только в памяти)."""
        probe = self._new_client(None)
        try:
            self._connect(probe)
            self._ask(probe, GetConfigRequest())
            return True
        except Exception:  # noqa: BLE001
            return False
        finally:
            try:
                probe.disconnect()
            except Exception:  # noqa: BLE001
                pass

    def is_authorized(self) -> bool:
        """Для окна входа: False — можно входить (непригодный ключ при этом заменён новым)."""
        try:
            self._check_login()
            return True
        except SessionLost as e:
            if e.dead_key:
                self.client.session.auth_key = None
                self._reopen()
                self._connect(self.client)
            return False

    def login_ttl(self) -> int:
        """Через сколько дней без использования Telegram завершает входы (настройка всего аккаунта)."""
        return self.client(GetAuthorizationsRequest()).authorization_ttl_days

    def set_login_ttl(self, days: int) -> int:
        self.client(SetAuthorizationTTLRequest(days))
        return self.login_ttl()

    def send_code(self, phone: str) -> None:
        self._phone = phone
        self._code_hash = self.client.send_code_request(phone).phone_code_hash

    def sign_in_code(self, code: str) -> bool:
        """True — вход выполнен; False — нужен облачный пароль (2FA)."""
        from telethon.errors import SessionPasswordNeededError
        try:
            self.client.sign_in(self._phone, code, phone_code_hash=self._code_hash)
            return True
        except SessionPasswordNeededError:
            return False

    def qr_login(self, on_url, should_stop) -> bool | None:
        """Вход по QR-коду (Telegram → Настройки → Устройства → Подключить устройство).

        on_url(url) вызывается для каждого нового QR (код обновляется примерно
        раз в 30 с). Возвращает True — вход выполнен, False — нужен облачный
        пароль, None — отменено (should_stop() вернул True).
        """
        from telethon.errors import SessionPasswordNeededError

        async def run():
            qr = await self.client.qr_login()
            on_url(qr.url)
            while True:
                # ждём весь срок жизни токена одним вызовом, чтобы не пропустить скан
                task = asyncio.ensure_future(qr.wait())
                while not task.done():
                    if should_stop():
                        task.cancel()
                        return None
                    await asyncio.sleep(0.25)
                try:
                    task.result()
                    return True
                except asyncio.TimeoutError:
                    await qr.recreate()
                    on_url(qr.url)

        try:
            return asyncio.get_event_loop().run_until_complete(run())
        except SessionPasswordNeededError:
            return False

    def sign_in_password(self, password: str) -> None:
        self.client.sign_in(password=password)

    def log_out(self) -> None:
        self.client.log_out()

    # ---- служебное ---------------------------------------------------------

    def _tg_message(self, msg_id: int, refresh: bool = False):
        if refresh or msg_id not in self._cache:
            m = self.client.get_messages(ME, ids=msg_id)
            if m is None:
                self._cache.pop(msg_id, None)
                return None
            self._cache[msg_id] = m
        return self._cache[msg_id]

    @staticmethod
    def _wrap(m) -> Message:
        size = m.file.size if m.file else 0
        return Message(m.id, m.message or "", size or 0)

    def _require(self, msg_id: int, refresh: bool = False):
        m = self._tg_message(msg_id, refresh)
        if m is None:
            raise TGVCError(f"Сообщение {msg_id} не найдено в «Избранном» (возможно, удалено).")
        return m

    # ---- API ---------------------------------------------------------------

    def me(self) -> dict:
        u = self.client.get_me()
        name = " ".join(x for x in [u.first_name, u.last_name] if x) or u.username or str(u.id)
        return {"id": u.id, "name": name, "username": u.username}

    def search(self, tag: str) -> list[Message]:
        out = []
        for m in self.client.iter_messages(ME, search=tag):
            if m.message and tag in m.message.split():
                self._cache[m.id] = m
                out.append(self._wrap(m))
        return out

    def get(self, msg_id: int) -> Message | None:
        m = self._tg_message(msg_id, refresh=True)
        return self._wrap(m) if m else None

    def send_text(self, text: str) -> int:
        m = self.client.send_message(ME, text, parse_mode=None, link_preview=False)
        return m.id

    def bot_messages(self, username: str, limit: int = 5) -> list[dict]:
        return [{"id": m.id, "text": m.message or "", "ts": m.date.timestamp() if m.date else 0}
                for m in self.client.get_messages(username, limit=limit) if not m.out]

    def delete_chat_messages(self, username: str, ids: list[int]) -> None:
        self.client.delete_messages(username, ids, revoke=True)

    def send_file(self, path: str, filename: str, caption: str, progress: Progress = None) -> int:
        m = self.client.send_file(
            ME, path, caption=caption, parse_mode=None, force_document=True,
            attributes=[DocumentAttributeFilename(filename)], progress_callback=progress,
        )
        self._cache[m.id] = m
        return m.id

    def send_bytes(self, data: bytes, filename: str, caption: str) -> int:
        bio = io.BytesIO(data)
        bio.name = filename
        m = self.client.send_file(
            ME, bio, caption=caption, parse_mode=None, force_document=True,
            attributes=[DocumentAttributeFilename(filename)],
        )
        self._cache[m.id] = m
        return m.id

    def replace_file(self, msg_id: int, data: bytes, filename: str, caption: str) -> None:
        bio = io.BytesIO(data)
        bio.name = filename
        m = self.client.edit_message(
            ME, msg_id, text=caption, parse_mode=None, file=bio, force_document=True,
            attributes=[DocumentAttributeFilename(filename)],
        )
        self._cache[msg_id] = m

    def delete_messages(self, msg_ids: list[int]) -> None:
        if msg_ids:
            self.client.delete_messages(ME, list(msg_ids), revoke=True)
            for mid in msg_ids:
                self._cache.pop(mid, None)

    def read_range(self, msg_id: int, offset: int, length: int) -> bytes:
        if length <= 0:
            return b""
        for attempt in (0, 1):
            m = self._require(msg_id, refresh=attempt == 1)
            try:
                start = offset - offset % RANGE_REQUEST
                count = (offset + length - start + RANGE_REQUEST - 1) // RANGE_REQUEST
                buf = bytearray()
                for chunk in self.client.iter_download(
                    m.media, offset=start, request_size=RANGE_REQUEST,
                    limit=count, file_size=m.file.size,
                ):
                    buf += chunk
                skip = offset - start
                data = bytes(buf[skip:skip + length])
                if len(data) != length:
                    raise TGVCError(f"Неполное чтение сообщения {msg_id}.")
                return data
            except FileReferenceExpiredError:
                if attempt == 1:
                    raise
        raise AssertionError("unreachable")

    def download(self, msg_id: int, dest: str, progress: Progress = None) -> None:
        for attempt in (0, 1):
            m = self._require(msg_id, refresh=attempt == 1)
            try:
                # Telethon дописывает расширение документа к пути без расширения («part1» → «part1.png»)
                # и может выбрать другое имя — кладём файл ровно туда, куда просили
                got = self.client.download_media(m, file=dest, progress_callback=progress)
                if not got:
                    raise TGVCError(f"Сообщение {msg_id} в «Избранном» не содержит файла.")
                if os.path.abspath(got) != os.path.abspath(dest):
                    os.replace(got, dest)
                return
            except FileReferenceExpiredError:
                if attempt == 1:
                    raise

    def close(self) -> None:
        self.client.disconnect()
