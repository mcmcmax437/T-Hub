-- IP-адреса — только для защиты от злоупотреблений (подделка статистики, спам отчётами, атаки).
-- Хранятся IP_RETENTION_DAYS (90) дней с последнего обращения, затем удаляются автоматически.
-- В сводке статистики не используются (там только страна). Удаляются вместе с остальными данными
-- установки по запросу пользователя (POST /v1/forget). См. PRIVACY.md.

CREATE TABLE install_ips (
    install_id  CHAR(32)    NOT NULL,
    ip          VARCHAR(45) NOT NULL,
    first_seen  DATETIME    NOT NULL,
    last_seen   DATETIME    NOT NULL,
    PRIMARY KEY (install_id, ip)
);

CREATE INDEX install_ips_last_seen ON install_ips (last_seen);
CREATE INDEX install_ips_ip ON install_ips (ip);

ALTER TABLE reports ADD COLUMN ip VARCHAR(45) NULL;
