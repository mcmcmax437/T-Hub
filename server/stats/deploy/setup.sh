#!/bin/bash
# Разовая установка сервиса статистики T-Hub на сервер (Ubuntu 22.04, от root).
#
#   bash setup.sh "<публичный ключ деплоя из GitHub Actions>"
#
# Делает только своё и ничего чужого не трогает:
#   • системный пользователь thub-stats, папка /usr/src/T-Hub-data-collection
#   • база thub_stats и пользователь MySQL thub_stats@localhost (права только на эту базу)
#   • /usr/src/T-Hub-data-collection/thub-stats.env (пароль базы, хеш ключа администратора)
#   • служба thub-stats (127.0.0.1:3040), таймер обновления базы стран
#   • сайт nginx thub.tereshkovych.com.ua + сертификат Let's Encrypt
#   • ключ деплоя в authorized_keys с правом запускать ТОЛЬКО /usr/src/T-Hub-data-collection/deploy.sh
# Ключ администратора записывается в $BASE/ADMIN_KEY.txt (только root) — заберите его и удалите файл.
set -euo pipefail
umask 022
HERE=$(cd "$(dirname "$0")" && pwd)
DOMAIN=thub.tereshkovych.com.ua
DEPLOY_PUBKEY=${1:-}
BASE=/usr/src/T-Hub-data-collection

id thub-stats >/dev/null 2>&1 || useradd --system --home "$BASE" --shell /usr/sbin/nologin thub-stats
mkdir -p "$BASE/geoip"
chmod 755 "$BASE"
[ -x "$BASE/venv/bin/python" ] || python3 -m venv "$BASE/venv"
"$BASE/venv/bin/pip" install -q --upgrade pip

install -m 755 "$HERE/deploy.sh" "$BASE/deploy.sh"
install -m 755 "$HERE/geoip-update.sh" "$BASE/geoip-update.sh"
install -m 755 "$HERE/configure-admin.sh" "$BASE/configure-admin.sh"

if [ ! -f /usr/src/T-Hub-data-collection/thub-stats.env ]; then
    DBPASS=$(openssl rand -hex 24)
    ADMIN_KEY=$(openssl rand -base64 33 | tr -d '/+=' | cut -c1-40)
    ADMIN_SHA=$(printf %s "$ADMIN_KEY" | sha256sum | cut -d' ' -f1)
    mysql -e "CREATE DATABASE IF NOT EXISTS thub_stats CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
              CREATE USER IF NOT EXISTS 'thub_stats'@'localhost' IDENTIFIED BY '$DBPASS';
              GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, DROP ON thub_stats.* TO 'thub_stats'@'localhost';"
    cat > /usr/src/T-Hub-data-collection/thub-stats.env <<EOF
DB_URL=mysql://thub_stats:$DBPASS@127.0.0.1:3306/thub_stats
ADMIN_KEY_SHA256=$ADMIN_SHA
GEOIP_DB=$BASE/geoip/country.mmdb
RETENTION_DAYS=365
EOF
    chown root:thub-stats /usr/src/T-Hub-data-collection/thub-stats.env
    chmod 640 /usr/src/T-Hub-data-collection/thub-stats.env
    # ключ администратора — в файл только для root (сервис хранит лишь хеш); заберите и удалите:
    #   ssh vps cat /usr/src/T-Hub-data-collection/ADMIN_KEY.txt   →   rm .../ADMIN_KEY.txt
    ( umask 077; echo "$ADMIN_KEY" > "$BASE/ADMIN_KEY.txt" )
    echo "ключ администратора сохранён в $BASE/ADMIN_KEY.txt (только root)"
fi

"$BASE/geoip-update.sh" || echo "база стран не скачана — страны будут «--», повторите позже"

install -m 644 "$HERE/thub-stats.service" /etc/systemd/system/thub-stats.service
cat > /etc/systemd/system/thub-stats-geoip.service <<EOF
[Unit]
Description=Update T-Hub stats country database
[Service]
Type=oneshot
ExecStart=$BASE/geoip-update.sh
EOF
cat > /etc/systemd/system/thub-stats-geoip.timer <<EOF
[Unit]
Description=Monthly update of T-Hub stats country database
[Timer]
OnCalendar=*-*-03 04:00:00
Persistent=true
[Install]
WantedBy=timers.target
EOF
systemctl daemon-reload
systemctl enable --now thub-stats-geoip.timer

# первая версия приложения — из этой же папки
tar -czf - -C "$HERE/.." --exclude deploy --exclude tests . | "$BASE/deploy.sh"
systemctl enable thub-stats

install -m 644 "$HERE/nginx-thub.conf" /etc/nginx/sites-available/thub
ln -sf /etc/nginx/sites-available/thub /etc/nginx/sites-enabled/thub
nginx -t
systemctl reload nginx
certbot --nginx -d "$DOMAIN" --non-interactive --redirect || \
    echo "сертификат не выпущен (DNS ещё не обновился?) — повторите: certbot --nginx -d $DOMAIN"

if [ -n "$DEPLOY_PUBKEY" ]; then
    LINE="command=\"$BASE/deploy.sh\",no-port-forwarding,no-X11-forwarding,no-agent-forwarding,no-pty $DEPLOY_PUBKEY"
    grep -qF "$DEPLOY_PUBKEY" /root/.ssh/authorized_keys 2>/dev/null || echo "$LINE" >> /root/.ssh/authorized_keys
fi
echo "готово: https://$DOMAIN/v1/health"
