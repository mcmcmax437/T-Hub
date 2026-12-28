"""Обновление T-Hub из самого приложения (сборка exe для Windows).

1. Сервер (GET /v1/meta) сообщает последнюю версию, ссылку на zip релиза GitHub, его размер и SHA-256.
2. download() качает zip во временную папку и сверяет SHA-256 — не совпал, ничего не ставим.
3. extract() распаковывает его (с защитой от путей вида ../ и C:\\) и находит папку с T-Hub.exe.
4. launch_install() пишет маленький скрипт PowerShell и запускает его отдельно: тот ждёт, пока приложение
   закроется, копирует новые файлы поверх папки программы (robocopy, лишние файлы не удаляются), и
   запускает новую версию. Если копирование не удалось — запускает прежнюю версию и пишет update.log.

Настройки, сессия, ключ и проекты лежат в папке данных (config.home()), а не рядом с exe, — их обновление
не трогает. В режиме из исходников и когда в папку программы нельзя писать, обновление не ставится —
пользователю открывается страница релиза.
"""

import errno
import hashlib
import http.client
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from . import __version__, config

ALLOWED_PREFIX = "https://github.com/mcmcmax437/T-Hub/releases/download/"
EXE_NAME = "T-Hub.exe"
CHUNK = 256 * 1024
RETRY_WAITS = (2, 4, 8, 15, 30)   # паузы между попытками, пока связь не вернулась, с


class UpdateError(Exception):
    pass


class Cancelled(UpdateError):
    pass


class ConnectionLost(UpdateError):
    """Связь так и не вернулась; скачанное сохранено, следующая попытка продолжит."""


def install_dir() -> Path:
    return Path(sys.executable).resolve().parent


def work_dir() -> Path:
    return Path(tempfile.gettempdir()) / "T-Hub-update"


def log_path() -> Path:
    return config.home() / "update.log"


def can_self_update() -> tuple[bool, str]:
    """(можно ли обновиться из приложения, причина если нет)."""
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return False, "not frozen"
    d = install_dir()
    if not (d / EXE_NAME).is_file():
        return False, "unexpected install folder"
    probe = d / f".thub-write-test-{os.getpid()}"
    try:
        probe.write_bytes(b"")
        probe.unlink()
    except OSError:
        return False, "install folder is read-only"
    return True, ""


def check_info(info: dict) -> None:
    """Проверить, что сервер дал всё нужное и ссылка ведёт на наш релиз GitHub."""
    url = str(info.get("download_url") or "")
    sha = str(info.get("download_sha256") or "")
    if not url.startswith(ALLOWED_PREFIX) or not url.lower().endswith(".zip"):
        raise UpdateError("unexpected download link")
    if len(sha) != 64 or any(c not in "0123456789abcdefABCDEF" for c in sha):
        raise UpdateError("no checksum for the update")


def download(info: dict, progress=None, cancel: threading.Event | None = None, on_retry=None) -> Path:
    """Скачать zip релиза и сверить SHA-256. progress(done_bytes, total_bytes).

    Обрыв связи не начинает загрузку заново: после паузы она продолжается с того же места.
    """
    check_info(info)
    url, sha = info["download_url"], info["download_sha256"].lower()
    cancel = cancel or threading.Event()
    wd = work_dir()
    wd.mkdir(parents=True, exist_ok=True)
    part = wd / f"{sha[:16]}.part"   # недокачанное: следующая попытка (и следующий запуск) продолжит с этого места
    for old in wd.iterdir():
        if old != part:
            shutil.rmtree(old, ignore_errors=True) if old.is_dir() else old.unlink(missing_ok=True)
    failures = 0
    while True:
        before = part.stat().st_size if part.exists() else 0
        try:
            _fetch(url, part, int(info.get("download_size") or 0), progress, cancel)
            break
        except (OSError, http.client.HTTPException) as e:  # обрыв, тайм-аут, нет сети
            if getattr(e, "errno", None) in (errno.ENOSPC, errno.EACCES):   # диск, а не сеть
                raise
            if isinstance(e, urllib.error.HTTPError) and e.code < 500 and e.code not in (408, 429):
                raise
            got = part.stat().st_size if part.exists() else 0
            failures = 0 if got > before else failures + 1   # считаем только попытки без продвижения
            if failures >= len(RETRY_WAITS):
                raise ConnectionLost(str(e)) from e
            if on_retry:
                on_retry()
            if cancel.wait(RETRY_WAITS[failures]):
                raise Cancelled("cancelled") from None
    h = hashlib.sha256()
    with open(part, "rb") as f:
        while chunk := f.read(CHUNK):
            h.update(chunk)
    if h.hexdigest() != sha:
        part.unlink(missing_ok=True)
        raise UpdateError("checksum mismatch — the download is damaged or was altered")
    dst = wd / f"T-Hub-{info.get('latest_version') or 'new'}.zip"
    os.replace(part, dst)
    return dst


def _fetch(url: str, part: Path, size: int, progress, cancel: threading.Event) -> None:
    """Докачать part до конца файла; обрыв посередине — ConnectionError, скачанное остаётся."""
    done = part.stat().st_size if part.exists() else 0
    if size and done >= size:
        if done == size:
            return
        part.unlink()
        done = 0
    headers = {"User-Agent": f"T-Hub/{__version__}"}
    if done:
        headers["Range"] = f"bytes={done}-"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
        if done and r.status != 206:   # сервер отдаёт файл целиком — начать сначала
            done = 0
        length = int(r.headers.get("Content-Length") or 0)
        total = done + length if length else size
        with open(part, "ab" if done else "wb") as f:
            while True:
                if cancel.is_set():
                    raise Cancelled("cancelled")
                chunk = r.read1(CHUNK)   # сколько уже пришло — чтобы медленная сеть не теряла скачанное
                if not chunk:
                    break
                f.write(chunk)
                done += len(chunk)
                if progress:
                    progress(done, total)
    if total and done < total:
        raise ConnectionError("connection closed before the end of the file")


def extract(zip_path: Path) -> Path:
    """Распаковать рядом и вернуть папку, где лежит T-Hub.exe."""
    out = zip_path.parent / "files"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    root = out.resolve()
    with zipfile.ZipFile(zip_path) as z:
        for name in z.namelist():
            target = (out / name).resolve()
            if root != target and root not in target.parents:
                raise UpdateError(f"unsafe path in archive: {name}")
        z.extractall(out)
    found = [p.parent for p in out.rglob(EXE_NAME)]
    if len(found) != 1:
        raise UpdateError("T-Hub.exe not found in the archive")
    return found[0]


SCRIPT = r"""
param([int]$AppPid, [string]$Src, [string]$Dst, [string]$Log, [string]$Work, [switch]$NoStart)
$ErrorActionPreference = 'Continue'
function Log($m) { Add-Content -LiteralPath $Log -Value ("{0:u} {1}" -f (Get-Date), $m) -Encoding UTF8 }
Log "update: waiting for T-Hub ($AppPid) to close"
try { Wait-Process -Id $AppPid -Timeout 120 -ErrorAction SilentlyContinue } catch {}
Start-Sleep -Milliseconds 800
& robocopy $Src $Dst /E /IS /IT /R:20 /W:1 /NP /NFL /NDL /NJH /NJS | Out-Null
$code = $LASTEXITCODE
if ($code -ge 8) {
    Log "update: copy FAILED (robocopy $code); starting the previous version"
} else {
    Log "update: files copied (robocopy $code)"
    Remove-Item -LiteralPath $Work -Recurse -Force -ErrorAction SilentlyContinue
}
if (-not $NoStart) { Start-Process -FilePath (Join-Path $Dst 'T-Hub.exe') -WorkingDirectory $Dst }
Log "update: done"
"""


def launch_install(new_dir: Path, info: dict) -> None:
    """Запустить установку в отдельном процессе; приложение после этого должно сразу закрыться."""
    ok, why = can_self_update()
    if not ok:
        raise UpdateError(why)
    script = work_dir() / "install-update.ps1"
    script.write_text(SCRIPT, "utf-8-sig")
    config.update_config({"update_pending": {"from": __version__, "to": info.get("latest_version"),
                                             "notes": str(info.get("release_notes") or "")[:8000]}})
    # без окна и в своей группе процессов — скрипт переживёт закрытие приложения
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    subprocess.Popen(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                      "-WindowStyle", "Hidden", "-File", str(script),
                      "-AppPid", str(os.getpid()), "-Src", str(new_dir), "-Dst", str(install_dir()),
                      "-Log", str(log_path()), "-Work", str(work_dir())],
                     creationflags=flags,
                     close_fds=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL)


def finished_update() -> dict | None:
    """После перезапуска: {"ok", "from", "to", "notes"} — результат прошлого обновления, один раз."""
    cfg = config.load_config()
    p = cfg.get("update_pending")
    if not isinstance(p, dict):
        return None
    config.update_config({}, remove=["update_pending"])
    return {**p, "ok": str(p.get("to") or "") == __version__}
