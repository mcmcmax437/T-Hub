"""«Хранилище»: просто файлы в «Избранном» — без проектов, версий и синхронизации.

Каждый файл — одно или несколько сообщений с меткой #tgvc_store (части по 1 ГБ: лимит
Telegram — 2 ГБ на файл). Отдельного каталога нет: список файлов — это поиск по метке,
поэтому на всех устройствах он одинаковый и ничего не нужно синхронизировать.

Подпись каждой части:
    📦 <имя файла | «файл T-Hub» при шифровании>
    #tgvc #tgvc_store
    sid: <id файла>
    part: <номер>/<всего>
    enc: 1 | 0
    meta: <base64 JSON с именем, размером и датой>   — только в первой части

С шифрованием (общая настройка «Шифровать») содержимое режется на блоки по 4 МБ, каждый
шифруется AES-256-GCM (служебные данные блока: id файла, часть, номер блока — блоки нельзя
переставить или подменить); имя файла тоже шифруется (в meta). Без шифрования файл уходит
обычным документом с настоящим именем — его видно и можно открыть прямо в Telegram.

Версии: файлы с одинаковым именем — версии одного файла (group_versions); в карточке —
последняя, остальные — в «Версиях». В meta записывается SHA-256 содержимого: тот же самый
файл второй раз не загружается (upload_new). Старые версии сами не удаляются.
"""

import base64
import hashlib
import json
import math
import os
import secrets
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from . import config
from .crypto import NONCE_SIZE
from .errors import TGVCError
from .remote.base import TAG, TAG_STORE, Remote, caption_fields

CHUNK = 4 * 1024 * 1024             # открытый текст одного зашифрованного блока
RECORD = NONCE_SIZE + CHUNK + 16    # блок в Telegram: nonce + шифротекст + тег GCM
PART = 256 * CHUNK                  # 1 ГБ исходных данных на одно сообщение
CAPTION_MAX = 1000                  # лимит подписи к файлу в Telegram — 1024 символа

Progress = Callable[[int, int], None] | None


@dataclass
class StoredFile:
    sid: str
    name: str
    size: int
    uploaded: float
    encrypted: bool
    parts: dict[int, int] = field(default_factory=dict)  # номер части → id сообщения
    total_parts: int = 1
    readable: bool = True    # meta расшифровалась (файл зашифрован этим же ключом)
    sha: str = ""            # SHA-256 содержимого (у файлов, загруженных до версий, — пусто)
    versions: list = field(default_factory=list, repr=False)  # все версии, новые первыми (group_versions)

    @property
    def version_no(self) -> int:
        """Номер версии: 1 — самая старая. Для файла без других версий — 1."""
        vs = self.versions or [self]
        return len(vs) - next((i for i, v in enumerate(vs) if v.sid == self.sid), 0)

    @property
    def complete(self) -> bool:
        return len(self.parts) == self.total_parts and all(i in self.parts for i in range(1, self.total_parts + 1))

    @property
    def message_ids(self) -> list[int]:
        return [self.parts[i] for i in sorted(self.parts)]


def _aad(sid: str, part: int, block: int) -> bytes:
    return f"tgvc-store:{sid}:{part}:{block}".encode()


def _meta_blob(cipher, meta: dict, sid: str) -> str:
    raw = json.dumps(meta, ensure_ascii=False).encode()
    return base64.urlsafe_b64encode(cipher.encrypt(raw, f"tgvc-store-meta:{sid}".encode())).decode()


def _read_meta(cipher, blob: str, sid: str) -> dict:
    raw = base64.urlsafe_b64decode(blob.encode())
    return json.loads(cipher.decrypt(raw, f"tgvc-store-meta:{sid}".encode()))


def _caption(sid: str, part: int, total: int, enc: bool, title: str, meta: str = "") -> str:
    lines = [f"📦 {title}", f"{TAG} {TAG_STORE}", f"sid: {sid}", f"part: {part}/{total}", f"enc: {int(enc)}"]
    if meta:
        lines.append(f"meta: {meta}")
    return "\n".join(lines)


# ---- список -------------------------------------------------------------------------------

def list_files(remote: Remote, cipher) -> list[StoredFile]:
    """Все файлы хранилища, новые первыми. Недогруженные (нет каких-то частей) — с complete=False."""
    files: dict[str, StoredFile] = {}
    metas: dict[str, str] = {}
    for m in remote.search(TAG_STORE):
        f = caption_fields(m.text)
        sid, part = f.get("sid"), f.get("part", "")
        if not sid or "/" not in part:
            continue
        try:
            idx, total = (int(x) for x in part.split("/", 1))
        except ValueError:
            continue
        sf = files.get(sid)
        if sf is None:
            sf = files[sid] = StoredFile(sid=sid, name="", size=0, uploaded=0.0,
                                         encrypted=f.get("enc") == "1", total_parts=total)
        sf.parts.setdefault(idx, m.id)
        if f.get("meta"):
            metas[sid] = f["meta"]
    out = []
    for sid, sf in files.items():
        blob = metas.get(sid)
        if blob is None:
            sf.readable = False
        else:
            try:
                if sf.encrypted and getattr(cipher, "plain", False):
                    raise TGVCError("encrypted")
                meta = _read_meta(cipher if sf.encrypted else _Plain, blob, sid)
                sf.name = str(meta.get("name") or sid)
                sf.size = int(meta.get("size") or 0)
                sf.uploaded = float(meta.get("uploaded") or 0)
                sf.sha = str(meta.get("sha") or "")
            except Exception:  # noqa: BLE001 — другой ключ или повреждённая подпись
                sf.readable = False
        out.append(sf)
    out.sort(key=lambda s: (s.uploaded, max(s.parts.values(), default=0)), reverse=True)
    return out


def _version_key(sf: StoredFile) -> str:
    if sf.readable and sf.complete and sf.name:
        return "n:" + sf.name.casefold()
    return "s:" + sf.sid  # недогруженные и чужие зашифрованные — отдельно


def group_versions(files: list[StoredFile]) -> list[StoredFile]:
    """Один элемент на имя файла — последняя версия; все версии (новые первыми) — в .versions."""
    groups: dict[str, list[StoredFile]] = {}
    for sf in files:
        groups.setdefault(_version_key(sf), []).append(sf)
    out = []
    for vs in groups.values():
        vs.sort(key=lambda s: (s.uploaded, max(s.parts.values(), default=0)), reverse=True)
        for v in vs:
            v.versions = vs
        out.append(vs[0])
    out.sort(key=lambda s: (s.uploaded, max(s.parts.values(), default=0)), reverse=True)
    return out


def file_sha256(path: str | Path, stop: Callable[[], None] | None = None) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(4 * 1024 * 1024):
            h.update(chunk)
            if stop:
                stop()  # пауза/отмена из очереди
    return h.hexdigest()


def find_same(files: list[StoredFile], sha: str) -> StoredFile | None:
    """Уже загруженный файл с тем же содержимым (по SHA-256)."""
    return next((f for f in files if sha and f.sha == sha and f.complete and f.readable), None)


def upload_new(remote: Remote, cipher, path: str | Path, progress: Progress = None,
               stop: Callable[[], None] | None = None) -> tuple[StoredFile, bool]:
    """Загрузить, если такого содержимого ещё нет. (файл, загружен ли). Тот же файл — (существующий, False);
    то же имя с другим содержимым — новая версия."""
    sha = file_sha256(path, stop)
    same = find_same(list_files(remote, cipher), sha)
    if same is not None:
        return same, False
    return upload(remote, cipher, path, progress, sha=sha), True


class _Plain:
    """Расшифровка meta файлов, загруженных без шифрования (независимо от текущей настройки)."""

    @staticmethod
    def encrypt(data: bytes, aad: bytes = b"") -> bytes:
        return data

    @staticmethod
    def decrypt(blob: bytes, aad: bytes = b"") -> bytes:
        return blob


# ---- загрузка в Telegram ---------------------------------------------------------------------

def upload(remote: Remote, cipher, path: str | Path, progress: Progress = None, sha: str | None = None) -> StoredFile:
    path = Path(path)
    if not path.is_file():
        raise TGVCError(f"Файл не найден: {path}")
    size = path.stat().st_size
    enc = not getattr(cipher, "plain", False)
    if size == 0 and not enc:
        raise TGVCError(f"Файл {path.name} пустой — Telegram не принимает пустые файлы.")
    sid = secrets.token_hex(6)
    total = max(1, math.ceil(size / PART))
    sha = sha or file_sha256(path)
    meta = _meta_blob(cipher if enc else _Plain, {"name": path.name, "size": size, "uploaded": time.time(),
                                                   "mtime": path.stat().st_mtime, "sha": sha}, sid)
    title = "файл T-Hub" if enc else path.name
    if len(_caption(sid, 1, total, enc, title, meta)) > CAPTION_MAX:
        raise TGVCError("Слишком длинное имя файла — переименуйте его и загрузите снова.")
    sf = StoredFile(sid=sid, name=path.name, size=size, uploaded=time.time(), encrypted=enc, total_parts=total,
                    sha=sha)
    sent = 0
    tmpdir = tempfile.mkdtemp(prefix="tgvc-store-")
    try:
        for idx in range(1, total + 1):
            start, length = (idx - 1) * PART, min(PART, size - (idx - 1) * PART)

            def cb(cur, _tot, base=sent, length=length):
                if progress:  # отправленные байты зашифрованной части чуть больше исходных — ограничиваем
                    progress(min(size, base + min(cur, length)), size)

            if enc:
                src = os.path.join(tmpdir, f"{sid}.{idx}")
                _encrypt_part(cipher, path, start, length, src, sid, idx)
                filename = f"{sid}.{idx}.tgvs"
            elif total == 1:
                src, filename = str(path), path.name
            else:
                src = os.path.join(tmpdir, f"{sid}.{idx}")
                _copy_range(path, start, length, src)
                filename = f"{path.name}.part{idx}"
            cap = _caption(sid, idx, total, enc, title if idx == 1 else f"{title} ({idx}/{total})",
                           meta if idx == 1 else "")
            try:
                sf.parts[idx] = remote.send_file(src, filename, cap, cb)
            except BaseException:
                remote.delete_messages(list(sf.parts.values()))  # не оставлять половину файла
                raise
            finally:
                if src != str(path):
                    os.remove(src)
            sent += length
    finally:
        try:
            os.rmdir(tmpdir)
        except OSError:
            pass
    if progress:
        progress(size, size)
    return sf


def _encrypt_part(cipher, path: Path, start: int, length: int, dest: str, sid: str, part: int) -> None:
    with open(path, "rb") as src, open(dest, "wb") as out:
        src.seek(start)
        left, block = length, 0
        while left > 0 or block == 0:  # пустой файл — один пустой блок, чтобы было что отправить
            data = src.read(min(CHUNK, left))
            out.write(cipher.encrypt(data, _aad(sid, part, block)))
            left -= len(data)
            block += 1
            if not data:
                break


def _copy_range(path: Path, start: int, length: int, dest: str) -> None:
    with open(path, "rb") as src, open(dest, "wb") as out:
        src.seek(start)
        left = length
        while left > 0:
            data = src.read(min(CHUNK, left))
            if not data:
                break
            out.write(data)
            left -= len(data)


# ---- скачивание -----------------------------------------------------------------------------

def download(remote: Remote, cipher, sf: StoredFile, dest: str | Path, progress: Progress = None) -> Path:
    """Скачивает файл в dest (полный путь к файлу). Пишет во временный файл и переименовывает в конце."""
    if not sf.complete:
        raise TGVCError("Файл загружен не полностью — его можно только удалить.")
    if sf.encrypted and getattr(cipher, "plain", False):
        raise TGVCError("Файл зашифрован, а шифрование сейчас выключено — включите его в настройках.")
    if not sf.readable:
        raise TGVCError("Файл зашифрован другим паролем шифрования — открыть его с этим ключом нельзя.")
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".tgvc-part")
    tmpdir = tempfile.mkdtemp(prefix="tgvc-store-")
    done = 0
    try:
        with open(tmp, "wb") as out:
            for idx in range(1, sf.total_parts + 1):
                part_len = min(PART, sf.size - (idx - 1) * PART)

                def cb(cur, tot, base=done, part_len=part_len):
                    if progress and tot:
                        progress(min(sf.size, base + int(part_len * cur / tot)), sf.size)

                piece = os.path.join(tmpdir, f"part{idx}")
                remote.download(sf.parts[idx], piece, cb)
                if sf.encrypted:
                    _decrypt_part(cipher, piece, out, sf.sid, idx)
                else:
                    with open(piece, "rb") as src:
                        while data := src.read(CHUNK):
                            out.write(data)
                os.remove(piece)
                done += part_len
        if tmp.stat().st_size != sf.size:
            raise TGVCError("Файл скачан не полностью или повреждён — попробуйте ещё раз.")
        os.replace(tmp, dest)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    finally:
        for p in Path(tmpdir).glob("*"):
            p.unlink(missing_ok=True)
        try:
            os.rmdir(tmpdir)
        except OSError:
            pass
    if progress:
        progress(sf.size, sf.size)
    return dest


def _decrypt_part(cipher, piece: str, out, sid: str, part: int) -> None:
    with open(piece, "rb") as src:
        block = 0
        while rec := src.read(RECORD):
            out.write(cipher.decrypt(rec, _aad(sid, part, block)))
            block += 1


def delete(remote: Remote, sf: StoredFile) -> None:
    remote.delete_messages(sf.message_ids)
    cached = cache_path(sf)
    if cached.exists():
        cached.unlink(missing_ok=True)


# ---- локальный кеш для «Открыть» ------------------------------------------------------------

def cache_path(sf: StoredFile) -> Path:
    """Куда скачивается файл для просмотра: ~/.tgvc/cache/storage/<sid>/<имя>."""
    safe = "".join(c for c in sf.name if c not in '<>:"/\\|?*').strip() or sf.sid
    return config.cache_dir() / "storage" / sf.sid / safe


def cached(sf: StoredFile) -> Path | None:
    p = cache_path(sf)
    return p if p.is_file() and p.stat().st_size == sf.size else None
