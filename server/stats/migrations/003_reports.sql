-- Отчёты о проблемах, которые пользователь отправил сам (Настройки → «Сообщить о проблеме»).
-- Доставляются администратору через бота; хранятся REPORT_RETENTION_DAYS (180) дней.
-- IP не хранится. Журнал приложения — только если пользователь отметил «Приложить журнал»,
-- уже очищенный на компьютере (домашняя папка и имя пользователя Windows заменены).

CREATE TABLE reports (
    id          BIGINT       NOT NULL AUTO_INCREMENT PRIMARY KEY,
    created     DATETIME     NOT NULL,
    install_id  CHAR(32)     NOT NULL,
    app_version VARCHAR(20)  NOT NULL DEFAULT '',
    os          VARCHAR(40)  NOT NULL DEFAULT '',
    lang        VARCHAR(8)   NOT NULL DEFAULT '',
    country     CHAR(2)      NOT NULL DEFAULT '--',
    body        TEXT         NOT NULL,              -- описание проблемы
    contact     VARCHAR(100) NOT NULL DEFAULT '',   -- как связаться (по желанию)
    context     TEXT         NULL,                  -- текст ошибки, из окна которой открыт отчёт
    log_gz      MEDIUMBLOB   NULL,                  -- журнал (gzip), если приложен
    sent        TINYINT      NOT NULL DEFAULT 0     -- доставлен администратору
);

CREATE INDEX reports_created ON reports (created);
CREATE INDEX reports_sent ON reports (sent);
