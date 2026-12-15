#!/bin/sh
set -eu

mkdir -p /app/logs
touch /app/logs/cron.log
chmod 0644 /app/logs/cron.log

python -c '
import os, shlex
with open("/app/env.sh", "w") as f:
    for k, v in os.environ.items():
        f.write(f"export {k}={shlex.quote(v)}\n")
'
chmod 0600 /app/env.sh

cat >/etc/cron.d/climagro <<EOF
SHELL=/bin/sh
PATH=/usr/local/sbin:/usr/local/bin:/sbin:/bin:/usr/sbin:/usr/bin
TZ=America/Sao_Paulo
50 23 * * * root . /app/env.sh && cd /app && /usr/local/bin/python /app/main.py >> /app/logs/cron.log 2>&1
EOF

chmod 0644 /etc/cron.d/climagro
rm -f /etc/cron.d/*.*

echo "Iniciando cron da aplicação (execução diária às 23:50)..." >&2
exec cron -f