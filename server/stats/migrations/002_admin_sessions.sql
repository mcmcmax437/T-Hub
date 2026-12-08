-- Сессии администратора: выдаются после подтверждения через Telegram-бота, что запрос пришёл
-- с аккаунта администратора (ADMIN_TG_ID). Хранится только хеш токена.

CREATE TABLE admin_sessions (
    token_hash  CHAR(64)    NOT NULL PRIMARY KEY,
    created     DATETIME    NOT NULL,
    expires     DATETIME    NOT NULL
);

CREATE INDEX admin_sessions_expires ON admin_sessions (expires);
