"""Collects the licenses of everything shipped inside the T-Hub app.

  python packaging/collect_licenses.py --notices          → rewrites THIRD_PARTY_NOTICES.md
  python packaging/collect_licenses.py --out <dir>        → copies all license texts into <dir>

The build script runs it with --out so every release carries the licenses of the bundled
Python packages, the Python runtime, the Rust crates of the core, and the LGPL/GPL texts for Qt.
"""

import argparse
import importlib.metadata as md
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Python packages bundled into the app (runtime dependencies and their dependencies)
PY_PACKAGES = [
    ("PySide6_Essentials", "PySide6 (Qt for Python)", "https://www.qt.io/qt-for-python"),
    ("shiboken6", "Shiboken6", "https://www.qt.io/qt-for-python"),
    ("Telethon", "Telethon", "https://github.com/LonamiWebs/Telethon"),
    ("cryptg", "cryptg", "https://github.com/cher-nov/cryptg"),
    ("cryptography", "cryptography", "https://github.com/pyca/cryptography"),
    ("cffi", "cffi", "https://github.com/python-cffi/cffi"),
    ("pycparser", "pycparser", "https://github.com/eliben/pycparser"),
    ("zstandard", "python-zstandard", "https://github.com/indygreg/python-zstandard"),
    ("segno", "Segno", "https://github.com/heuer/segno"),
    ("pyaes", "pyaes", "https://github.com/ricmoo/pyaes"),
    ("rsa", "Python-RSA", "https://github.com/sybrenstuvel/python-rsa"),
    ("pyasn1", "pyasn1", "https://github.com/pyasn1/pyasn1"),
]
LICENSE_WORDS = ("LICENSE", "LICENCE", "COPYING", "NOTICE", "AUTHORS")


def py_license(dist: md.Distribution) -> str:
    m = dist.metadata
    if m.get("License-Expression"):
        return m["License-Expression"]
    for c in m.get_all("Classifier") or []:
        if c.startswith("License ::"):
            return c.split("::")[-1].strip()
    return (m.get("License") or "see license file").splitlines()[0][:80]


def py_license_files(dist: md.Distribution) -> list[Path]:
    out = []
    for f in dist.files or []:
        if any(w in f.name.upper() for w in LICENSE_WORDS) and "Commercial" not in f.name:
            out.append(Path(dist.locate_file(f)))
    return out


def rust_crates() -> list[dict]:
    """Crates linked into the core (normal dependencies only, not build tools)."""
    cargo = shutil.which("cargo") or str(Path.home() / ".cargo" / "bin" / "cargo")
    meta = json.loads(subprocess.check_output(
        [cargo, "metadata", "--format-version", "1", "--manifest-path", str(ROOT / "rust" / "Cargo.toml")]))
    pkgs = {p["id"]: p for p in meta["packages"]}
    nodes = {n["id"]: n for n in meta["resolve"]["nodes"]}
    root = meta["resolve"]["root"]
    seen, stack = set(), [root]
    while stack:
        pid = stack.pop()
        for dep in nodes[pid]["deps"]:
            if any(k["kind"] is None for k in dep["dep_kinds"]) and dep["pkg"] not in seen:
                seen.add(dep["pkg"])
                stack.append(dep["pkg"])
    return sorted((pkgs[i] for i in seen), key=lambda p: p["name"])


def write_notices() -> None:
    lines = [
        "# Third-party notices",
        "",
        "T-Hub is distributed under the MIT License (see [LICENSE](LICENSE)). The Windows app",
        "bundles the open-source components listed below. Their full license texts are shipped",
        "with every release in the `licenses` folder next to `T-Hub.exe`.",
        "",
        "## Qt / PySide6 (LGPL-3.0)",
        "",
        "T-Hub uses Qt and PySide6 under the GNU Lesser General Public License v3",
        "([LICENSES/LGPL-3.0.txt](LICENSES/LGPL-3.0.txt), which builds on",
        "[LICENSES/GPL-3.0.txt](LICENSES/GPL-3.0.txt)). Qt is linked dynamically: the Qt and",
        "PySide6 libraries are separate DLL / .pyd files in the app folder and can be replaced with",
        "compatible versions you build yourself. The source code of Qt and PySide6 is available at",
        "https://download.qt.io/official_releases/QtForPython/ and https://code.qt.io/.",
        "No modifications were made to Qt or PySide6.",
        "",
        "## Python packages",
        "",
        "| Component | Version | License | Project |",
        "|---|---|---|---|",
    ]
    for pkg, title, url in PY_PACKAGES:
        d = md.distribution(pkg)
        lines.append(f"| {title} | {d.version} | {py_license(d)} | {url} |")
    lines += [
        f"| Python runtime | {sys.version.split()[0]} | PSF-2.0 (includes OpenSSL, libffi, zlib, …) |"
        " https://www.python.org |",
        "| PyInstaller bootloader | — | GPL-2.0 with bootloader exception | https://pyinstaller.org |",
        "",
        "## Rust crates (fast core `tgvc._core`)",
        "",
        "| Crate | Version | License |",
        "|---|---|---|",
    ]
    for c in rust_crates():
        lines.append(f"| {c['name']} | {c['version']} | {c.get('license') or 'see crate'} |")
    lines += [
        "",
        "## Trademarks",
        "",
        "Telegram is a trademark of Telegram FZ-LLC. T-Hub is an independent, unofficial client",
        "that uses the Telegram API; it is not affiliated with or endorsed by Telegram.",
        "",
    ]
    (ROOT / "THIRD_PARTY_NOTICES.md").write_text("\n".join(lines), "utf-8")
    print("THIRD_PARTY_NOTICES.md updated")


def copy_licenses(out: Path) -> None:
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    shutil.copy(ROOT / "LICENSE", out / "T-Hub-LICENSE.txt")
    shutil.copy(ROOT / "THIRD_PARTY_NOTICES.md", out / "THIRD_PARTY_NOTICES.md")
    for f in (ROOT / "LICENSES").iterdir():
        shutil.copy(f, out / f.name)
    for pkg, title, _ in PY_PACKAGES:
        d = md.distribution(pkg)
        dest = out / "python" / f"{d.metadata['Name']}-{d.version}"
        dest.mkdir(parents=True, exist_ok=True)
        for f in py_license_files(d):
            shutil.copy(f, dest / f.name)
    py_lic = Path(sys.base_prefix) / "LICENSE.txt"
    if py_lic.exists():
        (out / "python" / "Python").mkdir(parents=True, exist_ok=True)
        shutil.copy(py_lic, out / "python" / "Python" / "LICENSE.txt")
    for c in rust_crates():
        src = Path(c["manifest_path"]).parent
        dest = out / "rust" / f"{c['name']}-{c['version']}"
        files = [f for f in src.iterdir() if f.is_file() and any(w in f.name.upper() for w in LICENSE_WORDS)]
        dest.mkdir(parents=True, exist_ok=True)
        for f in files:
            shutil.copy(f, dest / f.name)
        if not files:
            (dest / "LICENSE.txt").write_text(f"{c['name']} {c['version']}: {c.get('license')}\n", "utf-8")
    count = sum(1 for _ in out.rglob("*") if _.is_file())
    print(f"{count} license files -> {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--notices", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.notices:
        write_notices()
    if a.out:
        copy_licenses(Path(a.out))
