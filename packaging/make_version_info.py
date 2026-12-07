"""Writes build/version_info.txt — the Windows version resource of T-Hub.exe (Properties → Details)."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
version = re.search(r'__version__ = "([^"]+)"', (ROOT / "tgvc" / "__init__.py").read_text("utf-8")).group(1)
nums = tuple(int(x) for x in (version.split(".") + ["0", "0", "0"])[:4])

TEMPLATE = f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={nums}, prodvers={nums}, mask=0x3f, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', 'Maksym Tereshkovych'),
      StringStruct('FileDescription', 'T-Hub - version control in Telegram Saved Messages'),
      StringStruct('FileVersion', '{version}'),
      StringStruct('InternalName', 'T-Hub'),
      StringStruct('LegalCopyright', 'Copyright (c) 2026 Maksym Tereshkovych. MIT License.'),
      StringStruct('OriginalFilename', 'T-Hub.exe'),
      StringStruct('ProductName', 'T-Hub'),
      StringStruct('ProductVersion', '{version}')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""

out = ROOT / "build" / "version_info.txt"
out.parent.mkdir(exist_ok=True)
out.write_text(TEMPLATE, "utf-8")
print(f"version_info.txt: {version}")
