# Сборка приложения в папку dist\TGVC (TGVC.exe + библиотеки).
# Запуск из корня репозитория:  powershell -ExecutionPolicy Bypass -File packaging\build_exe.ps1

$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
$py = Join-Path $root ".venv\Scripts\python.exe"

Set-Location $root
$running = Get-Process | Where-Object { $_.Path -like "$root\dist\*" }
if ($running) { throw "Сначала закройте запущенное приложение TGVC (процесс $($running.Id -join ', '))." }
& $py -m pip install -q pyinstaller pillow maturin

# Rust-ядро (tgvc._core): компилируется и кладётся рядом с пакетом tgvc
$env:Path = "$env:USERPROFILE\.cargo\bin;$env:Path"
$env:VIRTUAL_ENV = Join-Path $root ".venv"
& (Join-Path $root ".venv\Scripts\maturin.exe") develop --release
if ($LASTEXITCODE -ne 0) { throw "Не удалось собрать Rust-ядро (нужен Rust: https://rustup.rs)" }

& $py packaging\make_icon.py
& $py packaging\embed_credentials.py
if ($LASTEXITCODE -ne 0) { throw "Не удалось подготовить ключи приложения" }
$hidden = @("--hidden-import", "tgvc._core", "--hidden-import", "cryptg")
if (Test-Path (Join-Path $root "tgvc\_embedded_api.py")) { $hidden += @("--hidden-import", "tgvc._embedded_api") }

& $py -m PyInstaller @hidden `
    --noconfirm --clean --windowed `
    --name TGVC `
    --icon (Join-Path $root "packaging\icon.ico") `
    --add-data "$(Join-Path $root 'tgvc\gui\icon.png');tgvc\gui" `
    --distpath (Join-Path $root "build\dist-new") `
    --workpath (Join-Path $root "build") `
    --specpath (Join-Path $root "build") `
    --exclude-module tkinter `
    (Join-Path $root "packaging\tgvc_gui.py")
if ($LASTEXITCODE -ne 0) { throw "Сборка не удалась (код $LASTEXITCODE)" }

# Переносим сборку в dist\TGVC зеркалированием: сама папка не удаляется, поэтому сборка не падает,
# если dist\TGVC открыта в Проводнике (Windows не даёт удалить открытую папку, но даёт менять её содержимое).
$dest = Join-Path $root "dist\TGVC"
New-Item -ItemType Directory -Force $dest | Out-Null
robocopy (Join-Path $root "build\dist-new\TGVC") $dest /MIR /NFL /NDL /NJH /NJS /NP | Out-Null
if ($LASTEXITCODE -ge 8) { throw "Не удалось скопировать сборку в dist\TGVC (robocopy код $LASTEXITCODE)" }
$global:LASTEXITCODE = 0

Write-Host ""
Write-Host "Готово: $(Join-Path $root 'dist\TGVC\TGVC.exe')"
