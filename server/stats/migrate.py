"""Применяет новые миграции из migrations/ по порядку (001_…, 002_…).

Каждая миграция выполняется один раз; применённые записываются в schema_migrations.
Запускается при каждом деплое (GitHub Actions) — чтобы добавить новый параметр статистики,
достаточно положить файл 00N_описание.sql и отправить изменения в GitHub.

    python migrate.py            # DB_URL из окружения / .env
"""

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from db import DB  # noqa: E402
from settings import load_env  # noqa: E402


def migrate(db: DB, log=print) -> list[str]:
    applied_now = []
    with db.conn() as c:
        with c.cursor() as cur:
            cur.execute("CREATE TABLE IF NOT EXISTS schema_migrations ("
                        "name VARCHAR(100) NOT NULL PRIMARY KEY, applied_at DATETIME NOT NULL)")
            cur.execute("SELECT name FROM schema_migrations")
            done = {r[0] for r in cur.fetchall()}
            for f in sorted((HERE / "migrations").glob("*.sql")):
                if f.name in done:
                    continue
                sql = db.ddl(f.read_text("utf-8"))
                lines = [ln for ln in sql.splitlines() if not ln.strip().startswith("--")]
                for stmt in "\n".join(lines).split(";"):
                    if stmt.strip():
                        cur.execute(stmt)
                cur.execute("INSERT INTO schema_migrations (name, applied_at) VALUES (%s, CURRENT_TIMESTAMP)",
                            (f.name,))
                applied_now.append(f.name)
                log(f"applied {f.name}")
    if not applied_now:
        log("database is up to date")
    return applied_now


if __name__ == "__main__":
    load_env()
    migrate(DB(os.environ["DB_URL"]))
