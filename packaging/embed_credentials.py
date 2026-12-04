"""Готовит tgvc/_embedded_api.py — api_id/api_hash, встраиваемые в сборку.

Источник: packaging/api_credentials.json {"api_id": ..., "api_hash": "..."}.
Если файла нет, он создаётся из ~/.tgvc/config.json (ключи, введённые при
входе разработчика). Оба файла исключены из Git (.gitignore).
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "packaging" / "api_credentials.json"
OUT = ROOT / "tgvc" / "_embedded_api.py"


def main() -> int:
    if not SRC.exists():
        sys.path.insert(0, str(ROOT))
        from tgvc import config
        cfg = config.load_config()
        if cfg.get("api_id") and cfg.get("api_hash"):
            SRC.write_text(json.dumps({"api_id": int(cfg["api_id"]), "api_hash": cfg["api_hash"]}, indent=1),
                           "utf-8")
            print(f"Создан {SRC.name} из ~/.tgvc/config.json")
    if not SRC.exists():
        print("ВНИМАНИЕ: api_credentials.json не найден — пользователям придётся вводить свой api_id.")
        OUT.unlink(missing_ok=True)
        return 0
    data = json.loads(SRC.read_text("utf-8"))
    api_id, api_hash = int(data["api_id"]), str(data["api_hash"]).strip()
    if len(api_hash) != 32:
        print("ОШИБКА: api_hash должен состоять из 32 символов.")
        return 1
    OUT.write_text(
        "# Сгенерировано packaging/embed_credentials.py. Не добавляйте в Git.\n"
        f"API_ID = {api_id}\nAPI_HASH = {api_hash!r}\n", "utf-8")
    print(f"Ключи приложения встроены (api_id {api_id}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
