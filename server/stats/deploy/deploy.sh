#!/bin/bash
# Обновление сервиса статистики. Запускается GitHub Actions через ключ, которому разрешена
# только эта команда (authorized_keys: command="/usr/src/T-Hub-data-collection/deploy.sh",…).
# На вход (stdin) — архив tar.gz с содержимым server/stats.
#
# Порядок: распаковать во временную папку → зависимости → миграции базы → переключить → перезапуск →
# проверка /v1/health. Если сервис не поднялся — откат на предыдущую версию.
set -euo pipefail
umask 022

BASE=/usr/src/T-Hub-data-collection
NEW=$(mktemp -d "$BASE/release.XXXXXX")
trap 'rm -rf "$NEW"' EXIT

tar --no-same-owner -xzf - -C "$NEW"
test -f "$NEW/app.py" || { echo "архив без app.py"; exit 1; }
rm -rf "$NEW/tests"

"$BASE/venv/bin/pip" install -q --disable-pip-version-check -r "$NEW/requirements.txt"
chmod -R a+rX "$BASE/venv"
( cd "$NEW" && THUB_STATS_ENV=/usr/src/T-Hub-data-collection/thub-stats.env "$BASE/venv/bin/python" migrate.py )

chmod -R a+rX "$NEW"
rm -rf "$BASE/app.prev"
[ -d "$BASE/app" ] && mv "$BASE/app" "$BASE/app.prev"
mv "$NEW" "$BASE/app"
trap - EXIT

systemctl restart thub-stats
for i in $(seq 1 15); do
    if curl -fs http://127.0.0.1:3040/v1/health >/dev/null; then
        echo "deployed: $(date -u +%FT%TZ)"
        exit 0
    fi
    sleep 1
done

echo "сервис не ответил — откат"
journalctl -u thub-stats -n 30 --no-pager || true
if [ -d "$BASE/app.prev" ]; then
    rm -rf "$BASE/app.failed"; mv "$BASE/app" "$BASE/app.failed"; mv "$BASE/app.prev" "$BASE/app"
    systemctl restart thub-stats
fi
exit 1
