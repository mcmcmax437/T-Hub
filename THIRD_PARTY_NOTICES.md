# Third-party notices

T-Hub is distributed under the MIT License (see [LICENSE](LICENSE)). The Windows app
bundles the open-source components listed below. Their full license texts are shipped
with every release in the `licenses` folder next to `T-Hub.exe`.

## Qt / PySide6 (LGPL-3.0)

T-Hub uses Qt and PySide6 under the GNU Lesser General Public License v3
([LICENSES/LGPL-3.0.txt](LICENSES/LGPL-3.0.txt), which builds on
[LICENSES/GPL-3.0.txt](LICENSES/GPL-3.0.txt)). Qt is linked dynamically: the Qt and
PySide6 libraries are separate DLL / .pyd files in the app folder and can be replaced with
compatible versions you build yourself. The source code of Qt and PySide6 is available at
https://download.qt.io/official_releases/QtForPython/ and https://code.qt.io/.
No modifications were made to Qt or PySide6.

## Python packages

| Component | Version | License | Project |
|---|---|---|---|
| PySide6 (Qt for Python) | 6.12.1 | LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only | https://www.qt.io/qt-for-python |
| Shiboken6 | 6.12.1 | LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only | https://www.qt.io/qt-for-python |
| Telethon | 1.46.0 | MIT | https://github.com/LonamiWebs/Telethon |
| cryptg | 0.6.1 | CC0 1.0 Universal (CC0 1.0) Public Domain Dedication | https://github.com/cher-nov/cryptg |
| cryptography | 51.0.1 | Apache-2.0 OR BSD-3-Clause | https://github.com/pyca/cryptography |
| cffi | 2.1.1 | MIT-0 | https://github.com/python-cffi/cffi |
| pycparser | 3.12 | BSD-3-Clause | https://github.com/eliben/pycparser |
| python-zstandard | 0.25.0 | BSD-3-Clause | https://github.com/indygreg/python-zstandard |
| Segno | 1.6.6 | BSD License | https://github.com/heuer/segno |
| pyaes | 1.6.1 | MIT License | https://github.com/ricmoo/pyaes |
| Python-RSA | 4.9.1 | Apache Software License | https://github.com/sybrenstuvel/python-rsa |
| pyasn1 | 0.6.5 | BSD-2-Clause | https://github.com/pyasn1/pyasn1 |
| Python runtime | 3.13.7 | PSF-2.0 (includes OpenSSL, libffi, zlib, …) | https://www.python.org |
| PyInstaller bootloader | — | GPL-2.0 with bootloader exception | https://pyinstaller.org |

## Rust crates (fast core `tgvc._core`)

| Crate | Version | License |
|---|---|---|
| aead | 0.5.2 | MIT OR Apache-2.0 |
| aes | 0.8.4 | MIT OR Apache-2.0 |
| aes-gcm | 0.10.3 | Apache-2.0 OR MIT |
| block-buffer | 0.10.4 | MIT OR Apache-2.0 |
| cfg-if | 1.0.5 | MIT OR Apache-2.0 |
| cipher | 0.4.4 | MIT OR Apache-2.0 |
| cpufeatures | 0.2.17 | MIT OR Apache-2.0 |
| crossbeam-deque | 0.8.8 | MIT OR Apache-2.0 |
| crossbeam-epoch | 0.9.21 | MIT OR Apache-2.0 |
| crossbeam-utils | 0.8.23 | MIT OR Apache-2.0 |
| crypto-common | 0.1.7 | MIT OR Apache-2.0 |
| ctr | 0.9.2 | MIT OR Apache-2.0 |
| digest | 0.10.7 | MIT OR Apache-2.0 |
| either | 1.19.0 | MIT OR Apache-2.0 |
| fastcdc | 3.2.1 | MIT |
| generic-array | 0.14.7 | MIT |
| getrandom | 0.2.17 | MIT OR Apache-2.0 |
| ghash | 0.5.1 | Apache-2.0 OR MIT |
| heck | 0.5.0 | MIT OR Apache-2.0 |
| hex | 0.4.3 | MIT OR Apache-2.0 |
| indoc | 2.0.8 | MIT OR Apache-2.0 |
| inout | 0.1.4 | MIT OR Apache-2.0 |
| libc | 0.2.191 | MIT OR Apache-2.0 |
| memoffset | 0.9.1 | MIT |
| once_cell | 1.21.4 | MIT OR Apache-2.0 |
| opaque-debug | 0.3.1 | MIT OR Apache-2.0 |
| polyval | 0.6.2 | Apache-2.0 OR MIT |
| portable-atomic | 1.15.0 | Apache-2.0 OR MIT |
| proc-macro2 | 1.0.107 | MIT OR Apache-2.0 |
| pyo3 | 0.23.5 | MIT OR Apache-2.0 |
| pyo3-build-config | 0.23.5 | MIT OR Apache-2.0 |
| pyo3-ffi | 0.23.5 | MIT OR Apache-2.0 |
| pyo3-macros | 0.23.5 | MIT OR Apache-2.0 |
| pyo3-macros-backend | 0.23.5 | MIT OR Apache-2.0 |
| quote | 1.0.47 | MIT OR Apache-2.0 |
| rand_core | 0.6.4 | MIT OR Apache-2.0 |
| rayon | 1.12.0 | MIT OR Apache-2.0 |
| rayon-core | 1.13.0 | MIT OR Apache-2.0 |
| sha2 | 0.10.9 | MIT OR Apache-2.0 |
| subtle | 2.6.1 | BSD-3-Clause |
| syn | 2.0.119 | MIT OR Apache-2.0 |
| target-lexicon | 0.12.16 | Apache-2.0 WITH LLVM-exception |
| typenum | 1.20.1 | MIT OR Apache-2.0 |
| unicode-ident | 1.0.27 | (MIT OR Apache-2.0) AND Unicode-3.0 |
| unindent | 0.2.4 | MIT OR Apache-2.0 |
| universal-hash | 0.5.1 | MIT OR Apache-2.0 |
| wasi | 0.11.1+wasi-snapshot-preview1 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT |
| zstd | 0.13.6 | BSD-3-Clause |
| zstd-safe | 7.4.2 | BSD-3-Clause |
| zstd-sys | 2.2.0+zstd.1.6.0 | BSD-3-Clause AND BSD-2-Clause |

## Trademarks

Telegram is a trademark of Telegram FZ-LLC. T-Hub is an independent, unofficial client
that uses the Telegram API; it is not affiliated with or endorsed by Telegram.
