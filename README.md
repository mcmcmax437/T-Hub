<p align="center">
  <img src="tgvc/gui/icon.png" width="128" alt="T-Hub logo">
</p>

<h1 align="center">T-Hub</h1>

<p align="center">
  <b>Version control for your files — stored in your own Telegram “Saved Messages”.</b><br>
  No servers, no channels, no bots. Every Telegram user already has the storage.
</p>

<p align="center">
  Windows · Python + Rust · Qt (PySide6) · English · Українська · Русский · Polski
</p>

---

T-Hub is a standalone version control system (not Git) with a desktop app that feels like
GitHub Desktop. It keeps your projects, their full history and branches in the
**Saved Messages** chat of your Telegram account — storage you already have, on every device.

You decide how the data is stored:

- **Encrypted** (recommended) — files are packed, compressed and encrypted with AES-256-GCM
  on your computer before upload. Neither Telegram nor anyone else can read them.
- **Unencrypted** — every file appears in Saved Messages as a regular document with its real
  name, so you can open or download it right in Telegram on any device.

## Features

- **Change tracking** — T-Hub notices edited, added and deleted files and offers to save and
  send them in one click (“Save & send”), just like GitHub Desktop.
- **Versions & history** — every saved version of every file; preview, compare (line diff
  for text) and restore any of them.
- **Branches & merging** — create, switch, merge and delete branches; three-way line merge
  with conflict markers, binary conflicts kept side by side as `.theirs`.
- **Resumable uploads** — what was already sent is saved every 30 seconds; after a dropped
  connection (or pressing Stop in the upload queue) the next send continues where it left off.
  Click the progress bar to see which files are still waiting.
- **Auto-sync folders** — click the sync badge on a project card and every change in that folder
  on your PC is saved and sent to Telegram automatically once the files stop changing.
- **Delete file versions** — remove any old version of a file from the history (File versions →
  Delete version); the history in Telegram is rewritten and other computers follow it on the next pull.
- **Sync between computers** — push / pull / clone; download a whole project or just one
  folder or file without history. Concurrent writes from two devices are detected.
- **Drag & drop** — drop files or folders into the window: they go to the open folder, or
  T-Hub offers to track the folder in place or create a new project.
- **Large files** — files over 4 MB are split by content (FastCDC), so after an edit only
  the changed chunks are uploaded. Identical content is stored once (SHA-256 addressing).
- **Fast core in Rust** — parallel hashing, chunking, compression and encryption on all CPU
  cores (see benchmarks below).
- **Sign in with a QR code** or phone number, two-step verification supported.
- **Dark / light theme** with a slider in the header (smooth switch, no restart), four interface languages, button press animations, password
  fields with a show / hide toggle.
- **Command line** — every operation is also available as `tgvc <command>`.
- **Report a problem** — Settings → Report an issue, or the button in any error dialog: describe
  what happened, optionally attach the app log (you can view it first; your home folder and Windows
  user name are hidden) and send it straight to the developer.
- **Usage statistics** — country (derived from IP on the server; the IP itself is kept for 90 days
  only to protect against abuse), app version, launches, time in the app, which features are used, rounded sizes and
  error types. Never file or project names, contents, phone number or Telegram account. On by
  default; turn it off in Settings → Usage statistics, where you can also delete everything the server
  holds for your install. See the [Privacy Policy](PRIVACY.md). Server code: `server/stats`.
  The statistics dashboard opens only for the administrator's Telegram account: the app checks
  a salted scrypt hash of the account ID and @username (both must match) locally; the server then sends a one-time
  code to the administrator's chat through a bot, and the app reads it there and deletes it — no passwords, and regular users' IDs never leave the PC.

## Install (Windows)

Download the latest release, unpack it anywhere and run `T-Hub.exe`. Python is not needed.

On first start:

1. Sign in to Telegram: scan the QR code (Telegram → Settings → Devices → Link Desktop Device)
   or use your phone number.
2. Choose whether to encrypt your data. With encryption you create a **T-Hub encryption
   password** — keep it safe: without it the data cannot be recovered. You can change the
   mode later in Settings; projects that were already sent keep their mode.

Your session and key are stored locally in `%USERPROFILE%\.tgvc\`. Never share this folder.

## How it works

| Message in Saved Messages | What it holds |
|---|---|
| `#tgvc_key` | salt and a check value for the encryption password (the password never leaves your PC) |
| `#tgvc_head` (one per project) | project state: branches, list of packs, version counter |
| `#tgvc_pack` | packs of objects: file contents, folder trees, commits |
| `#tgvc_file` (unencrypted projects) | a project file as a regular document |

- Objects are addressed by the SHA-256 of their content.
- In encrypted projects each object inside a pack is compressed (zstd) and encrypted
  (AES-256-GCM) separately, so a single file can be fetched with a range request without
  downloading the whole pack.
- If a project changed on another device, `push` is rejected until you `pull`.

Projects keep a local `.tgvc/` folder with settings, branches and an object cache.

### Architecture

```
Desktop app (Qt / PySide6)                       tgvc/gui/
Logic: branches, merge, sync (Python)            tgvc/*.py
Fast core tgvc._core (Rust, PyO3)                rust/src/lib.rs
  • parallel SHA-256 hashing on all cores
  • content-defined chunking of large files (FastCDC, 1–16 MB chunks)
  • pack building, AES-256-GCM encryption, decryption and verification
Telegram: Telethon + cryptg (MTProto accelerator)
```

Benchmark — a project with 5,000 files plus one 512 MB file (32 cores):

| Operation | Pure Python | With Rust core |
|---|---|---|
| First change scan | 42.6 s | 2.6 s |
| Commit | 14.0 s | 3.9 s |
| Building a 513 MB pack | 26.0 s | 1.8 s |

## Command line

```powershell
cd D:\MyProject
tgvc init                      # create a project (name = folder name)
tgvc status                    # what changed
tgvc diff                      # line-by-line changes
tgvc commit -m "First version" # save a version (the whole folder, no staging area)
tgvc push                      # send to Saved Messages
tgvc log --oneline             # history
```

On another computer:

```powershell
tgvc projects                         # projects in Saved Messages
tgvc clone MyProject                  # download a project
tgvc pull                             # get new changes
tgvc get MyProject src/app -o .\out   # download only a folder, without history
```

Branches: `tgvc checkout -b feature`, `tgvc merge feature`, `tgvc branch`.
Auto-save: `tgvc watch --push`. Files to skip go into `.tgvcignore` (same syntax as `.gitignore`).

## Building from source

Requirements: Python 3.10+, Rust (https://rustup.rs) and Visual Studio Build Tools (C++).

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install maturin
$env:VIRTUAL_ENV = "$PWD\.venv"; .\.venv\Scripts\maturin.exe develop --release
.\.venv\Scripts\tgvc-gui.exe          # run the desktop app
```

Build the standalone app into `dist\T-Hub\`:

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build_exe.ps1
```

The build embeds the app's Telegram `api_id` / `api_hash` from `packaging\api_credentials.json`
(not stored in Git; get your own at https://my.telegram.org → API development tools), makes the
icon from `packaging\logo.png`, and copies the licenses of all bundled components into
`dist\T-Hub\licenses\`. App log: `%USERPROFILE%\.tgvc\tgvc-gui.log`.

Tests (run against a local imitation of Saved Messages):

```powershell
.\.venv\Scripts\python.exe tests\test_e2e.py
.\.venv\Scripts\python.exe tests\test_plain.py
.\.venv\Scripts\python.exe tests\test_resume.py
.\.venv\Scripts\python.exe tests\test_delete_version.py
```

## Limitations

- Service messages are visible in Saved Messages. **Do not delete `#tgvc_*` messages** —
  part of the history would be lost.
- Telegram rate-limits requests; with large uploads T-Hub waits as long as the server asks.
- Telegram gives no storage guarantees. Keep important projects backed up elsewhere too.
- Unencrypted projects send each file as a separate message, which is slower for projects
  with thousands of small files.

## License

T-Hub is released under the [MIT License](LICENSE).
It bundles open-source components (Qt / PySide6 under LGPL-3.0, Telethon, cryptography,
Rust crates and others) — see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and
[LICENSES/](LICENSES).

T-Hub is an independent project. It uses the Telegram API but is not affiliated with,
endorsed or sponsored by Telegram. Telegram is a trademark of Telegram FZ-LLC.
