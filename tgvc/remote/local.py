"""Имитация «Избранного» в локальной папке — для тестов и работы без сети."""

import json
import os
import shutil
from pathlib import Path

from .base import Message, Progress, Remote


class LocalRemote(Remote):
    def __init__(self, root: str):
        self.root = Path(root)
        (self.root / "files").mkdir(parents=True, exist_ok=True)
        self.meta_path = self.root / "messages.json"

    def _load(self) -> dict:
        if self.meta_path.exists():
            return json.loads(self.meta_path.read_text("utf-8"))
        return {"next": 1, "messages": {}}

    def _save(self, meta: dict) -> None:
        tmp = self.meta_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(meta, ensure_ascii=False), "utf-8")
        os.replace(tmp, self.meta_path)

    def _new(self, text: str, filename: str | None) -> tuple[int, Path | None]:
        meta = self._load()
        mid = meta["next"]
        meta["next"] += 1
        meta["messages"][str(mid)] = {"text": text, "filename": filename}
        self._save(meta)
        return mid, (self.root / "files" / str(mid)) if filename else None

    def me(self) -> dict:
        return {"id": 0, "name": os.environ.get("USERNAME") or os.environ.get("USER") or "local"}

    def bot_messages(self, username: str, limit: int = 5) -> list[dict]:
        """Локальный режим (тесты): входящие от ботов лежат в inbox.json [{"bot", "id", "text", "ts"}]."""
        from ..config import read_json
        box = [m for m in (read_json(self.root / "inbox.json", []) or []) if m.get("bot") == username]
        return sorted(box, key=lambda m: -m["id"])[:limit]

    def delete_chat_messages(self, username: str, ids: list[int]) -> None:
        from ..config import read_json, write_json
        p = self.root / "inbox.json"
        write_json(p, [m for m in (read_json(p, []) or []) if not (m.get("bot") == username and m["id"] in ids)])

    def search(self, tag: str) -> list[Message]:
        meta = self._load()
        out = []
        for mid, m in meta["messages"].items():
            if tag in m["text"].split():
                out.append(self.get(int(mid)))
        return sorted(out, key=lambda m: -m.id)

    def get(self, msg_id: int) -> Message | None:
        m = self._load()["messages"].get(str(msg_id))
        if m is None:
            return None
        p = self.root / "files" / str(msg_id)
        return Message(msg_id, m["text"], p.stat().st_size if p.exists() else 0)

    def send_text(self, text: str) -> int:
        return self._new(text, None)[0]

    def send_file(self, path: str, filename: str, caption: str, progress: Progress = None) -> int:
        mid, p = self._new(caption, filename)
        shutil.copyfile(path, p)
        if progress:
            size = p.stat().st_size
            progress(size, size)
        return mid

    def send_bytes(self, data: bytes, filename: str, caption: str) -> int:
        mid, p = self._new(caption, filename)
        p.write_bytes(data)
        return mid

    def replace_file(self, msg_id: int, data: bytes, filename: str, caption: str) -> None:
        meta = self._load()
        meta["messages"][str(msg_id)] = {"text": caption, "filename": filename}
        (self.root / "files" / str(msg_id)).write_bytes(data)
        self._save(meta)

    def delete_messages(self, msg_ids: list[int]) -> None:
        meta = self._load()
        for mid in msg_ids:
            meta["messages"].pop(str(mid), None)
            try:
                (self.root / "files" / str(mid)).unlink()
            except OSError:
                pass
        self._save(meta)

    def read_range(self, msg_id: int, offset: int, length: int) -> bytes:
        with open(self.root / "files" / str(msg_id), "rb") as f:
            f.seek(offset)
            return f.read(length)

    def download(self, msg_id: int, dest: str, progress: Progress = None) -> None:
        shutil.copyfile(self.root / "files" / str(msg_id), dest)
