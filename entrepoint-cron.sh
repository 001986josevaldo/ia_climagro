#!/bin/sh
set -eu

mkdir -p /app/logs
chmod 0644 /app/logs/cron.log 2>/dev/null || true

cat >/etc/cron.d/climagro <<EOF
TZ=America/Sao_Paulo
SHELL=/bin/sh
50 23 * * * cd /app && /usr/local/bin/python /app/main.py >> /app/logs/cron.log 2>&1
EOF

chmod 0644 /etc/cron.d/climagro
rm -f /etc/cron.d/*.*

echo "Iniciando cron da aplicação..." >&2
exec cron -f