#!/usr/bin/env bash
# Deploy the latest BiteMePlz code (no sudo needed):   bash ~/apps/bitemeplz/update.sh
# Takes a database backup first, then: pull -> libraries -> migrate -> web build -> graceful restart.
set -euo pipefail
B=/home/gymrec/apps/bitemeplz; export XDG_RUNTIME_DIR=/run/user/$(id -u)
BR="${1:-server-setup}"
bash $B/backup.sh pre-deploy
cd $B/app && git fetch -q origin && git checkout -q "$BR" && git pull -q --ff-only origin "$BR"
echo "code: $(git log --oneline -1)"
VIRTUAL_ENV=$B/venv /home/gymrec/.local/bin/uv pip install -q -r backend/requirements.txt
cd backend && set -a && . ./.env && set +a
$B/venv/bin/python manage.py migrate --noinput
$B/venv/bin/python manage.py collectstatic --noinput >/dev/null
[ -d /var/www/bitemeplz/web ] && bash $B/deploy/build-web.sh
systemctl --user reload bite-api          # gunicorn swaps workers without dropping requests
systemctl --user restart bite-sse bite-celery bite-beat   # phones reconnect by themselves
sleep 3
systemctl --user is-active bite-api bite-sse bite-celery bite-beat bite-postgres bite-redis
curl -s -o /dev/null -w "API check: %{http_code}\n" -H "Host: localhost" http://127.0.0.1:8101/api/shops/
