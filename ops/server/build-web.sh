#!/usr/bin/env bash
# Builds the React app and publishes it to /var/www/bitemeplz/web (old files kept 1 day for open tabs).
set -euo pipefail
B=/home/gymrec/apps/bitemeplz; W=/var/www/bitemeplz/web
cd $B/app/frontend
# Public address (SEO tags, sitemap) comes from the backend's FRONTEND_URL
SITE=$(grep -E '^FRONTEND_URL=' $B/secrets/.env | cut -d= -f2- | tr -d '"' | sed 's#/*$##')
SITE=${SITE:-https://demoapp.tech}
npm ci --no-audit --no-fund --loglevel=error >/dev/null
VITE_SITE_URL="$SITE" npm run build >/dev/null
cat > dist/robots.txt <<ROBOTS
# REC Food — $SITE
User-agent: *
Allow: /
Disallow: /api/
Disallow: /admin/
Disallow: /backoffice
Disallow: /shopadmin
Disallow: /cart
Disallow: /orders
Disallow: /order/
Disallow: /profile

Sitemap: $SITE/sitemap.xml
ROBOTS
cat > dist/sitemap.xml <<SITEMAP
<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>$SITE/</loc><lastmod>$(date +%F)</lastmod><changefreq>daily</changefreq><priority>1.0</priority></url>
  <url><loc>$SITE/login</loc><changefreq>monthly</changefreq><priority>0.5</priority></url>
  <url><loc>$SITE/register</loc><changefreq>monthly</changefreq><priority>0.6</priority></url>
</urlset>
SITEMAP
# copy new hashed assets first, then the entry files, so no phone ever loads a page whose files are missing
mkdir -p $W/assets
cp -a dist/assets/. $W/assets/
find dist -maxdepth 1 -type f ! -name index.html -exec cp -a {} $W/ \;
for d in dist/*/; do [ "$(basename $d)" = assets ] || cp -a "$d" $W/; done
cp -a dist/index.html $W/index.html.new && mv -f $W/index.html.new $W/index.html
find $W/assets -type f -mtime +1 -delete
echo "web app published"
