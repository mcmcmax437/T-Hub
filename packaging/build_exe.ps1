# Сборка приложения в папку dist\T-Hub (T-Hub.exe + библиотеки и лицензии).
# Запуск из корня репозитория:  powershell -ExecutionPolicy Bypass -File packaging\build_exe.ps1

$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
$py = Join-Path $root ".venv\Scripts\python.exe"

Set-Location $root
$running = Get-Process | Where-Object { $_.Path -like "$root\dist\*" }
if ($running) { throw "Сначала закройте запущенное приложение T-Hub (процесс $($running.Id -join ', '))." }
& $py -m pip install -q pyinstaller pillow maturin

# Rust-ядро (tgvc._core): компилируется и кладётся рядом с пакетом tgvc
$env:Path = "$env:USERPROFILE\.cargo\bin;$env:Path"
$env:VIRTUAL_ENV = Join-Path $root ".venv"
& (Join-Path $root ".venv\Scripts\maturin.exe") develop --release
if ($LASTEXITCODE -ne 0) { throw "Не удалось собрать Rust-ядро (нужен Rust: https://rustup.rs)" }

& $py packaging\make_icon.py
if ($LASTEXITCODE -ne 0) { throw "Не удалось сделать иконку из packaging\logo.png" }
& $py packaging\make_version_info.py
& $py packaging\embed_credentials.py
if ($LASTEXITCODE -ne 0) { throw "Не удалось подготовить ключи приложения" }
$hidden = @("--hidden-import", "tgvc._core", "--hidden-import", "cryptg")
if (Test-Path (Join-Path $root "tgvc\_embedded_api.py")) { $hidden += @("--hidden-import", "tgvc._embedded_api") }

& $py -m PyInstaller @hidden `
    --noconfirm --clean --windowed `
    --name T-Hub `
    --icon (Join-Path $root "packaging\icon.ico") `
    --version-file (Join-Path $root "build\version_info.txt") `
    --add-data "$(Join-Path $root 'tgvc\gui\icon.png');tgvc\gui" `
    --add-data "$(Join-Path $root 'PRIVACY.md');tgvc\gui" `
    --distpath (Join-Path $root "build\dist-new") `
    --workpath (Join-Path $root "build") `
    --specpath (Join-Path $root "build") `
    --exclude-module tkinter `
    (Join-Path $root "packaging\tgvc_gui.py")
if ($LASTEXITCODE -ne 0) { throw "Сборка не удалась (код $LASTEXITCODE)" }

# Лицензии всех встроенных компонентов (Qt/PySide6 — LGPL-3.0, Python-пакеты, Rust-крейты)
$built = Join-Path $root "build\dist-new\T-Hub"
& $py packaging\collect_licenses.py --out (Join-Path $built "licenses")
if ($LASTEXITCODE -ne 0) { throw "Не удалось собрать лицензии" }
Copy-Item (Join-Path $root "LICENSE") (Join-Path $built "LICENSE.txt")
Copy-Item (Join-Path $root "THIRD_PARTY_NOTICES.md") (Join-Path $built "THIRD_PARTY_NOTICES.md")

# Переносим сборку в dist\T-Hub зеркалированием: сама папка не удаляется, поэтому сборка не падает,
# если dist\T-Hub открыта в Проводнике (Windows не даёт удалить открытую папку, но даёт менять её содержимое).
$dest = Join-Path $root "dist\T-Hub"
New-Item -ItemType Directory -Force $dest | Out-Null
robocopy $built $dest /MIR /NFL /NDL /NJH /NJS /NP | Out-Null
if ($LASTEXITCODE -ge 8) { throw "Не удалось скопировать сборку в dist\T-Hub (robocopy код $LASTEXITCODE)" }
$global:LASTEXITCODE = 0

Write-Host ""
$exe = Join-Path $dest "T-Hub.exe"

# Ярлык на рабочем столе (старый ярлык TGVC заменяется новым)
$desktop = [Environment]::GetFolderPath("Desktop")
Remove-Item (Join-Path $desktop "TGVC.lnk") -ErrorAction SilentlyContinue
$lnk = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $desktop "T-Hub.lnk"))
$lnk.TargetPath = $exe
$lnk.WorkingDirectory = $dest
$lnk.IconLocation = "$exe,0"
$lnk.Description = "T-Hub — version control in Telegram Saved Messages"
$lnk.Save()

Write-Host "Готово: $exe"
