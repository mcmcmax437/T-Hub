"""Доступ к базе: MySQL на сервере, SQLite — в тестах. Запросы пишутся с %s."""

import re
import sqlite3
from contextlib import contextmanager
from urllib.parse import unquote, urlparse


class DB:
    def __init__(self, url: str):
        self.url = url
        u = urlparse(url)
        self.kind = u.scheme
        if self.kind == "sqlite":
            self.path = url[len("sqlite:///"):]
        elif self.kind == "mysql":
            self.params = dict(host=u.hostname or "127.0.0.1", port=u.port or 3306,
                               user=unquote(u.username or ""), password=unquote(u.password or ""),
                               database=u.path.lstrip("/"), charset="utf8mb4", autocommit=True)
        else:
            raise ValueError("DB_URL: mysql://… или sqlite:///…")

    @contextmanager
    def conn(self):
        if self.kind == "sqlite":
            c = sqlite3.connect(self.path)
            try:
                yield _SqliteConn(c)
                c.commit()
            finally:
                c.close()
        else:
            import pymysql
            c = pymysql.connect(**self.params)
            try:
                yield c
            finally:
                c.close()

    # ---- диалекты -----------------------------------------------------------------------

    def ddl(self, sql: str) -> str:
        if self.kind == "sqlite":
            sql = re.sub(r"BIGINT\s+NOT NULL AUTO_INCREMENT PRIMARY KEY", "INTEGER PRIMARY KEY AUTOINCREMENT", sql)
        return sql

    def upsert_install(self) -> str:
        cols = "install_id, first_seen, last_seen, country, app_version, os, lang, theme"
        vals = "%s, %s, %s, %s, %s, %s, %s, %s"
        upd = ["last_seen", "country", "app_version", "os", "lang", "theme"]
        if self.kind == "sqlite":
            return (f"INSERT INTO installs ({cols}) VALUES ({vals}) ON CONFLICT(install_id) DO UPDATE SET "
                    + ", ".join(f"{c}=excluded.{c}" for c in upd))
        return (f"INSERT INTO installs ({cols}) VALUES ({vals}) ON DUPLICATE KEY UPDATE "
                + ", ".join(f"{c}=VALUES({c})" for c in upd))


class _SqliteConn:
    """Обёртка sqlite3 с курсором, понимающим %s (как у pymysql)."""

    def __init__(self, c):
        self.c = c

    def cursor(self):
        return _SqliteCursor(self.c.cursor())


class _SqliteCursor:
    def __init__(self, cur):
        self.cur = cur

    def execute(self, sql, args=()):
        return self.cur.execute(sql.replace("%s", "?"), tuple(args))

    def executemany(self, sql, rows):
        return self.cur.executemany(sql.replace("%s", "?"), [tuple(r) for r in rows])

    def fetchall(self):
        return self.cur.fetchall()

    @property
    def lastrowid(self):
        return self.cur.lastrowid

    @property
    def rowcount(self):
        return self.cur.rowcount

    def fetchone(self):
        return self.cur.fetchone()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.cur.close()
