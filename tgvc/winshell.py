"""Регистрация в Windows: ярлык в меню «Пуск» и имя «thub».

Поиск Windows находит программы по ярлыкам меню «Пуск». «T-Hub» он делит на слова «T» и «Hub»,
поэтому на запрос «thub» (без дефиса) ничего не находил. Здесь:
  • ярлык «T-Hub» в меню «Пуск» (без него программы из zip-архива в поиске нет вообще);
  • в описании ярлыка — «THub», а в App Paths — имена thub.exe и t-hub.exe: так программа находится
    и по «thub», и через Win + R → thub.
Всё — в профиле пользователя (HKCU, %APPDATA%), без прав администратора. Делается один раз
для каждой папки программы: после переноса папки ярлык и записи обновятся при следующем запуске.
"""

import os
import subprocess
import sys
import threading
from pathlib import Path

from . import config

APP_PATHS = r"Software\Microsoft\Windows\CurrentVersion\App Paths"
ALIASES = ("thub.exe", "t-hub.exe")
SHORTCUT = "T-Hub.lnk"
DESCRIPTION = "T-Hub (THub) - Telegram version control"  # ASCII: так надёжнее передаётся в PowerShell
VERSION = 1  # поднять, если меняется то, что здесь регистрируется


def start_menu_dir() -> Path:
    return Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs"


def _register_aliases(exe: Path) -> None:
    import winreg
    for name in ALIASES:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, APP_PATHS + "\\" + name) as k:
            winreg.SetValueEx(k, "", 0, winreg.REG_SZ, str(exe))
            winreg.SetValueEx(k, "Path", 0, winreg.REG_SZ, str(exe.parent))


def _create_shortcut(exe: Path) -> None:
    lnk = start_menu_dir() / SHORTCUT
    lnk.parent.mkdir(parents=True, exist_ok=True)

    def q(s) -> str:  # строка для PowerShell в одинарных кавычках
        return "'" + str(s).replace("'", "''") + "'"

    script = (f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut({q(lnk)});"
              f"$s.TargetPath={q(exe)};$s.WorkingDirectory={q(exe.parent)};"
              f"$s.IconLocation={q(str(exe) + ',0')};$s.Description={q(DESCRIPTION)};$s.Save()")
    subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                    "-Command", script], check=True, timeout=60,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _stamp_path() -> Path:
    # отдельный файл, а не config.json: регистрация идёт в фоновом потоке и не должна
    # пересекаться с записью настроек из окна
    return config.home() / "shell-registered.txt"


def register(exe: Path | None = None, force: bool = False) -> bool:
    """Зарегистрировать программу (если ещё не сделано для этой папки). True — что-то обновлено."""
    exe = Path(exe or sys.executable).resolve()
    stamp = f"{VERSION}|{os.path.normcase(str(exe))}"
    sp = _stamp_path()
    try:
        done = sp.read_text("utf-8").strip() == stamp
    except OSError:
        done = False
    if not force and done and (start_menu_dir() / SHORTCUT).is_file():
        return False
    _register_aliases(exe)
    _create_shortcut(exe)
    sp.parent.mkdir(parents=True, exist_ok=True)
    sp.write_text(stamp, "utf-8")
    return True


def register_in_background() -> None:
    """При запуске собранной программы: регистрация в фоне, ошибки — только в журнал."""
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return  # запуск из исходников (python) не регистрируем

    def run():
        try:
            if register():
                print("Windows: ярлык в меню «Пуск» и имя thub зарегистрированы", file=sys.stderr)
        except Exception as e:  # noqa: BLE001
            print(f"Windows: регистрация в меню «Пуск» не удалась: {e!r}", file=sys.stderr)

    threading.Thread(target=run, name="winshell", daemon=True).start()
