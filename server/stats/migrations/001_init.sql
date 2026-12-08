-- Анонимная статистика использования T-Hub.
-- Никаких имён файлов/проектов, телефонов, аккаунтов Telegram и IP-адресов: страна
-- определяется по IP при приёме и сохраняется только двухбуквенным кодом.

CREATE TABLE installs (
    install_id  CHAR(32)    NOT NULL PRIMARY KEY,   -- случайный ID установки (не связан с аккаунтом)
    first_seen  DATETIME    NOT NULL,
    last_seen   DATETIME    NOT NULL,
    country     CHAR(2)     NOT NULL DEFAULT '--',
    app_version VARCHAR(20) NOT NULL DEFAULT '',
    os          VARCHAR(40) NOT NULL DEFAULT '',
    lang        VARCHAR(8)  NOT NULL DEFAULT '',
    theme       VARCHAR(8)  NOT NULL DEFAULT ''
);

CREATE TABLE events (
    id          BIGINT      NOT NULL AUTO_INCREMENT PRIMARY KEY,
    install_id  CHAR(32)    NOT NULL,
    name        VARCHAR(40) NOT NULL,
    ts          DATETIME    NOT NULL,
    country     CHAR(2)     NOT NULL DEFAULT '--',
    app_version VARCHAR(20) NOT NULL DEFAULT '',
    props       TEXT        NULL,                    -- JSON: короткие значения, без личных данных
    num         BIGINT      NULL                     -- числовое значение события (длительность сессии, с)
);

CREATE INDEX events_ts ON events (ts);
CREATE INDEX events_name_ts ON events (name, ts);
CREATE INDEX events_install_ts ON events (install_id, ts);
