#!/usr/bin/env bash
# Puts BiteMePlz online at https://DOMAIN. Run ONCE, with sudo:
#     sudo bash /home/gymrec/apps/bitemeplz/deploy/install-bite-nginx.sh food.rajalakshmi.org
# Safe for the gym site: it only ADDS /etc/nginx/conf.d/bitemeplz.conf and two snippets,
# tests nginx before every reload, and removes its own file again if anything fails.
set -uo pipefail
[ "$(id -u)" = 0 ] || { echo "Run with sudo"; exit 1; }
DOMAIN="${1:-}"
[[ "$DOMAIN" =~ ^[a-z0-9.-]+\.[a-z]{2,}$ ]] || { echo "Usage: sudo bash $0 your.domain.name"; exit 1; }
D=/home/gymrec/apps/bitemeplz/deploy; W=/var/www/bitemeplz; CONF=/etc/nginx/conf.d/bitemeplz.conf
PUBLIC_IP=182.95.237.230

echo "1/6 checking DNS for $DOMAIN"
IPS=$(getent ahostsv4 "$DOMAIN" | awk '{print $1}' | sort -u | tr '\n' ' ')
echo "    $DOMAIN -> ${IPS:-nothing}"
echo "$IPS" | grep -qw "$PUBLIC_IP" || { echo "!! $DOMAIN does not point to $PUBLIC_IP yet. Ask college IT to add an A record, then run again."; exit 1; }

rollback() {
  echo "!! $1 -> removing the BiteMePlz site again (gym site untouched)"
  rm -f "$CONF"
  nginx -t && systemctl reload nginx
  exit 1
}

echo "2/6 web folders"
install -d -o gymrec -g gymrec -m 755 $W $W/web $W/static $W/media

echo "3/6 app settings + web files (as gymrec)"
sudo -u gymrec bash $D/apply-domain.sh "$DOMAIN" || { echo "!! app step failed"; exit 1; }

echo "4/6 temporary HTTP site for the certificate"
install -m 644 $D/bite-proxy.conf   /etc/nginx/snippets/bite-proxy.conf
install -m 644 $D/bite-headers.conf /etc/nginx/snippets/bite-headers.conf
if [ ! -f /etc/letsencrypt/live/$DOMAIN/fullchain.pem ]; then
  cat > "$CONF" <<HTTPONLY
server {
    listen 80; listen [::]:80; server_name $DOMAIN;
    location ^~ /.well-known/acme-challenge/ { root $W/web; default_type text/plain; }
    location / { return 404; }
}
HTTPONLY
  nginx -t || rollback "nginx -t failed (http-only)"
  systemctl reload nginx || rollback "reload failed"
  echo "5/6 certificate (Let's Encrypt, auto-renews)"
  certbot certonly --webroot -w $W/web -d "$DOMAIN" --non-interactive --agree-tos --keep-until-expiring \
     --deploy-hook "systemctl reload nginx" || rollback "certbot failed"
else
  echo "5/6 certificate already present"
fi

echo "6/6 full HTTPS site"
sed "s/__DOMAIN__/$DOMAIN/g" $D/bite.conf.template > "$CONF"
nginx -t || rollback "nginx -t failed"
systemctl reload nginx || rollback "reload failed"
sleep 2
R() { curl -sk --resolve "$DOMAIN:443:127.0.0.1" -o /dev/null -w '%{http_code}' -m 10 "https://$DOMAIN$1"; }
[ "$(R /)" = 200 ]            || rollback "smoke test: home page did not answer 200"
[ "$(R /api/shops/)" = 200 ]  || rollback "smoke test: API did not answer 200"
[ "$(R /static/admin/css/base.css)" = 200 ] || echo "   (warning: admin static files not found)"
G=$(curl -sk --resolve gym.rajalakshmi.org:443:127.0.0.1 -o /dev/null -w '%{http_code}' -m 10 https://gym.rajalakshmi.org/)
echo "   gym site still answers: $G"
echo "BiteMePlz is LIVE at https://$DOMAIN"
echo "To take it offline: sudo rm $CONF && sudo nginx -t && sudo systemctl reload nginx"
