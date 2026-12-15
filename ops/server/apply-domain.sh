#!/usr/bin/env bash
# Runs as gymrec (called by install-bite-nginx.sh). Points the app at its domain and
# moves web files to /var/www/bitemeplz so nginx can read them.
set -euo pipefail
DOMAIN="$1"; B=/home/gymrec/apps/bitemeplz; W=/var/www/bitemeplz
export XDG_RUNTIME_DIR=/run/user/$(id -u)
sed -i "s/BITE_DOMAIN/$DOMAIN/g" $B/secrets/.env
sed -i "s#^MEDIA_ROOT=.*#MEDIA_ROOT=$W/media#; s#^STATIC_ROOT=.*#STATIC_ROOT=$W/static#" $B/secrets/.env
grep -q "^ALLOWED_HOSTS=.*$DOMAIN" $B/secrets/.env || { echo "domain not set in .env"; exit 1; }
cp -a $B/media/. $W/media/ 2>/dev/null || true
bash $B/deploy/build-web.sh
cd $B/app/backend && set -a && . ./.env && set +a
$B/venv/bin/python manage.py collectstatic --noinput >/dev/null
systemctl --user restart bite-api bite-sse bite-celery bite-beat
echo "app now uses https://$DOMAIN"
