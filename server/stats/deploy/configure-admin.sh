#!/bin/bash
# Привязать доступ к статистике к Telegram-аккаунту администратора (запуск на сервере от root):
#
#   bash /usr/src/T-Hub-data-collection/configure-admin.sh
#
# Спросит токен бота (ввод скрыт), числовой Telegram-ID и тег (@username) аккаунта администратора
# (доступ откроется, только если совпадут оба), запишет их в thub-stats.env и перезапустит службу.
# Подходит любой ваш существующий бот, даже работающий в другой программе: сервис только отправляет
# через него код входа и не читает его сообщения. Нужно одно: с аккаунта администратора боту
# хотя бы раз написали /start. Повторный запуск — сменить бота или аккаунт.
set -euo pipefail
umask 022
BASE=/usr/src/T-Hub-data-collection
ENV="$BASE/thub-stats.env"
[ -f "$ENV" ] || { echo "нет $ENV — сначала setup.sh"; exit 1; }

read -r -s -p "Токен бота (ввод скрыт): " TOKEN; echo
[[ "$TOKEN" =~ ^[0-9]+:[A-Za-z0-9_-]{30,}$ ]] || { echo "это не похоже на токен бота"; exit 1; }
read -r -p "Telegram-ID аккаунта администратора (число): " TGID
[[ "$TGID" =~ ^[0-9]{3,15}$ ]] || { echo "ID должен быть числом"; exit 1; }
read -r -p "Тег аккаунта администратора (@username): " TGUSER
TGUSER=${TGUSER#@}
[[ "$TGUSER" =~ ^[A-Za-z0-9_]{4,32}$ ]] || { echo "тег — 4–32 символа: буквы, цифры, _"; exit 1; }

BOT=$(curl -fsS "https://api.telegram.org/bot$TOKEN/getMe" | python3 -c 'import json,sys; print(json.load(sys.stdin)["result"]["username"])') \
    || { echo "Telegram не принял токен"; exit 1; }

set_var() {  # заменить или дописать KEY=VALUE
    grep -v "^$1=" "$ENV" > "$ENV.new" || true
    echo "$1=$2" >> "$ENV.new"
    chown root:thub-stats "$ENV.new"; chmod 640 "$ENV.new"
    mv "$ENV.new" "$ENV"
}
CHAT=$(curl -fsS "https://api.telegram.org/bot$TOKEN/getChat?chat_id=$TGID" | python3 -c 'import json,sys; print((json.load(sys.stdin)["result"].get("username") or "").lower())')     || { echo "бот не видит аккаунт $TGID — напишите боту /start с этого аккаунта и повторите"; exit 1; }
[ "$CHAT" = "$(echo "$TGUSER" | tr 'A-Z' 'a-z')" ] || { echo "у аккаунта $TGID тег @$CHAT, а не @$TGUSER"; exit 1; }
curl -fsS "https://api.telegram.org/bot$TOKEN/sendMessage" --data-urlencode "chat_id=$TGID"     --data-urlencode "text=✅ T-Hub: этот бот будет присылать вам коды входа в статистику." >/dev/null     || { echo "бот не может написать аккаунту $TGID — напишите боту /start"; exit 1; }

set_var TG_BOT_TOKEN "$TOKEN"
set_var ADMIN_TG_ID "$TGID"
set_var ADMIN_TG_USERNAME "$TGUSER"
grep -q "^ADMIN_HINT_SALT=" "$ENV" || set_var ADMIN_HINT_SALT "$(openssl rand -hex 16)"

systemctl restart thub-stats
sleep 2
curl -fsS http://127.0.0.1:3040/v1/admin/hint >/dev/null && echo "готово: бот @$BOT, администратор $TGID (@$TGUSER)" \
    || { echo "служба не ответила — journalctl -u thub-stats -n 30"; exit 1; }
