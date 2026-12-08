#!/bin/bash
# Обновляет базу «IP → страна» (DB-IP Country Lite, бесплатно, CC BY 4.0). Раз в месяц по таймеру.
set -euo pipefail
DIR=/usr/src/T-Hub-data-collection/geoip
mkdir -p "$DIR"
for m in "$(date -u +%Y-%m)" "$(date -u -d '-1 month' +%Y-%m)"; do
    if curl -fsSL "https://download.db-ip.com/free/dbip-country-lite-$m.mmdb.gz" -o "$DIR/new.mmdb.gz"; then
        gunzip -f "$DIR/new.mmdb.gz"
        mv "$DIR/new.mmdb" "$DIR/country.mmdb"
        chmod 644 "$DIR/country.mmdb"
        echo "geoip $m"
        systemctl try-restart thub-stats || true
        exit 0
    fi
done
echo "не удалось скачать базу стран" >&2
exit 1
