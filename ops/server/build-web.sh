#!/usr/bin/env bash
# Builds the React app and publishes it to /var/www/bitemeplz/web (old files kept 1 day for open tabs).
set -euo pipefail
B=/home/gymrec/apps/bitemeplz; W=/var/www/bitemeplz/web
cd $B/app/frontend
npm ci --no-audit --no-fund --loglevel=error >/dev/null
npm run build >/dev/null
# copy new hashed assets first, then the entry files, so no phone ever loads a page whose files are missing
mkdir -p $W/assets
cp -a dist/assets/. $W/assets/
find dist -maxdepth 1 -type f ! -name index.html -exec cp -a {} $W/ \;
for d in dist/*/; do [ "$(basename $d)" = assets ] || cp -a "$d" $W/; done
cp -a dist/index.html $W/index.html.new && mv -f $W/index.html.new $W/index.html
find $W/assets -type f -mtime +1 -delete
echo "web app published"
