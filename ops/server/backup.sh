#!/usr/bin/env bash
# BiteMePlz backup: database dump + uploaded images. Keeps 14 days.  bash ~/apps/bitemeplz/backup.sh [tag]
set -euo pipefail
umask 077
B=/home/gymrec/apps/bitemeplz; OUT=/home/gymrec/backups/bitemeplz; TAG="${1:-daily}"; TS=$(date +%Y%m%d-%H%M)
mkdir -p $OUT && chmod 700 $OUT
PGPASSWORD="$(cat $B/secrets/pg_superuser)" /usr/lib/postgresql/18/bin/pg_dump -h 127.0.0.1 -p 5433 -U bite_admin -Fc -f $OUT/bitemeplz.$TAG.$TS.dump bitemeplz
MEDIA=$(grep -E '^MEDIA_ROOT=' $B/secrets/.env | cut -d= -f2-)
[ -d "$MEDIA" ] && tar -czf $OUT/media.$TAG.$TS.tgz -C "$MEDIA" . 2>/dev/null || true
cp $B/secrets/.env $OUT/env.$TS.bak && chmod 600 $OUT/env.$TS.bak
find $OUT -type f -mtime +14 -delete
echo "backup: $OUT/bitemeplz.$TAG.$TS.dump ($(du -h $OUT/bitemeplz.$TAG.$TS.dump | cut -f1))"
