# REC Food

**Campus food ordering for Rajalakshmi Engineering College.** Students order from campus canteens and shops, pay by wallet or UPI, and pick up without standing in the queue.

- Live (demo): https://demoapp.tech
- Planned domain: https://food.rajalakshmi.org

React 18 · TypeScript · Vite · Tailwind · Django 5.2 · DRF · PostgreSQL · Redis · Celery · PWA

---

## Contents

1. [What it does](#what-it-does)
2. [Who uses it](#who-uses-it)
3. [Main features](#main-features)
4. [Paper bills and printers](#paper-bills-and-printers)
5. [How it is built](#how-it-is-built)
6. [Project layout](#project-layout)
7. [Run it locally](#run-it-locally)
8. [Server deployment](#server-deployment)
9. [Settings (environment variables)](#settings-environment-variables)
10. [Useful commands](#useful-commands)
11. [Guides for users](#guides-for-users)
12. [Before go-live checklist](#before-go-live-checklist)

---

## What it does

1. A student opens the site (or installs it as an app), picks a shop and adds items to the cart.
2. They pay with their **REC Food wallet** or **UPI / card (PayU)**.
3. They get an order number and a **QR code**. Made-to-order shops show live progress (for example *Received → Cooking → Ready*).
4. At the counter, the shop scans the QR or types the order number. The order is complete.
5. Or the student prints a **one-time paper bill** at a campus printer and hands it over.

Unpaid or uncollected orders expire automatically, and the money goes back to the wallet according to the shop's rules.

## Who uses it

| Role | Where they log in | What they can do |
| --- | --- | --- |
| **Student / staff** | `/login` | Browse shops, order, pay, track orders, wallet, paper bill |
| **Shop admin** | `/shopadmin/login` | Products, stock, orders, order verification, offers, transactions, sub-admins |
| **Shop sub-admin** | `/shopadmin/login` | Day-to-day counter work for one shop (cannot manage sub-admins) |
| **Super admin** | `/backoffice/login` | Everything: shops, users, banners, offers, printers, reports, logs, analytics, and any shop's workspace |
| **Print kiosk** | `/print-station` | A paired kiosk or tablet that prints bills (no user login) |

## Main features

**For students**
- Mobile-first PWA with home-page banners, shop search, and a Swiggy-style profile page
- Departments and years for REC (searchable dropdowns at sign-up)
- Cart, offers with automatic discount, and a clear bill showing the item total, offer and amount paid
- Wallet top-up and order payment by PayU (UPI, cards, net banking)
- Live order status over SSE, falling back to polling
- Branded emails for OTP sign-up, password reset and order receipts

**For shops**
- Per-product item type: *ready item* (normal pickup) or *made to order* (goes through the shop's steps)
- Editable made-to-order steps per shop, plus auto open/close by shop hours
- Live stock with reservation at checkout, given back on expiry or cancel
- QR or order-number verification, with a full order history and paper-bill badge
- Offers (percentage or flat, minimum order, dates, codes), transactions and sub-admins

**For the super admin**
- Dashboard, shops, users (safe delete: accounts with orders, payments, wallet money or a shop cannot be deleted)
- Home banners (desktop and mobile images, links, schedule, ordering, click counts)
- Printers (network thermal printers and kiosks)
- Analytics, financial reports, shop logs, student logs and **student analytics**:
  - from browsing to ordering, busy hours (IST) and day-by-day trends
  - top products, most active students and customer groups
- Clear messages everywhere: *no data*, *wrong filter*, *offline*, *no access* and *server problem* are shown separately

## Paper bills and printers

A student can print **one** paper bill for a paid order. After it prints, the paper is the proof of payment:
- the order is marked completed
- there is no QR check after that
- there is no expiry refund

Only the super admin can print a copy, and it is marked **DUPLICATE**.

Two kinds of printers, both added in **Back office → Printers**:

| Kind | How it works | Setup |
| --- | --- | --- |
| **Network printer** | The server sends ESC/POS straight to the printer over the campus LAN (TCP 9100) and checks paper first | Give it a name, its private IP and paper width (58/80 mm) |
| **Kiosk** | A kiosk or tablet with a USB thermal printer opens `/print-station` in Chrome, pairs with a 6-digit code, and prints over WebUSB | Press *Pair*, type the code on the kiosk, connect the printer |

The student only sees printers that are online, by name (never IPs). Jobs time out after 90 seconds. A failed print can be retried on another printer.

## How it is built

```
Browser / PWA (React)
   │  HTTPS (JWT)                     SSE /api/events/stream/
   ▼                                        ▼
nginx ──► gunicorn (Django REST API)    uvicorn (SSE)
              │        │                     │
         PostgreSQL   Redis  ◄───── event bus (pub/sub)
                        │
                 Celery worker + Celery beat
         (order expiry, shop hours, emails, network printing)
```

- **API:** Django REST Framework with role-based permissions and separate throttles for login, OTP, payments and printing
- **Real time:** one SSE stream per browser for stock, orders and wallet, with a polling fallback
- **Background:** Celery for expiry and refunds, shop open/close, emails and print delivery
- **Payments:** PayU, with server-side hash checks, a webhook and a reconcile endpoint (Razorpay code is kept for old orders)
- **Media:** local `media/` on the server (Azure Blob is optional)

## Project layout

```
backend/
  api/
    models.py            users, shops, products, orders, transactions, offers, banners, printers, logs
    views.py             main API (users, shops, products, orders, wallet)
    offer_views.py       offers            banner_views.py   home banners
    print_views.py       printers + kiosk agent API   printing.py   ESC/POS bills
    analytics_views.py   student analytics
    order_flow.py        made-to-order steps          order_ops.py  expiry / refunds
    inventory.py         stock reservation            payu.py       PayU payments
    sse_views.py         live events                  tasks.py      Celery tasks
    emails.py            branded emails
  startup/               site settings, REC departments and years
  rec_kiosk/             Django settings, Celery, ASGI
frontend/src/
  pages/                 student, admin (back office) and shopAdmin pages
  pages/PrintStationPage.tsx   kiosk print page
  layouts/               student, admin and shop layouts
  components/            UI, banners, paper bill card, QR, wallet
  api.ts                 API client + apiErrorMessage()
docs/guides/             Student and Officials guides (PDF + source)
ops/server/              server setup: nginx, systemd units, build, update, backup
```

## Run it locally

Backend:
```bash
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # set DEBUG=True for local work
python manage.py migrate
python manage.py setup_superuser
python manage.py runserver
```

Frontend:
```bash
cd frontend
npm install
echo "VITE_API_BASE_URL=http://localhost:8000" > .env.local
npm run dev                   # http://localhost:5173
```

For live updates and background jobs locally, also run Redis and:
```bash
celery -A rec_kiosk worker -l info
celery -A rec_kiosk beat -l info
```

## Server deployment

The live site runs on the college server without Docker, as systemd **user** services in their own `bite.slice`, so it stays separate from the gym app on the same machine. Everything is in `ops/server/`.

| Service | What it runs |
| --- | --- |
| `bite-api` | gunicorn (Django API) |
| `bite-sse` | uvicorn (live events) |
| `bite-celery` / `bite-beat` | background jobs and schedules |
| `bite-postgres` / `bite-redis` | own PostgreSQL and Redis |
| `bite-backup.timer` | nightly database backup, kept 14 days |

Update the live site, which takes a backup, pulls, migrates, builds, reloads and runs a health check:
```bash
bash ~/apps/bitemeplz/update.sh ui-redesign
```

Moving to the real domain: `ops/server/apply-domain.sh` (see the comments in the script).

`docker-compose.yml` is still in the repo for container setups, but the live server does not use it.

## Settings (environment variables)

Backend (`backend/.env`; on the server, secrets live outside the repo):

| Variable | Purpose |
| --- | --- |
| `SECRET_KEY`, `JWT_SECRET` | Required (32+ characters each) when `DEBUG` is off |
| `DEBUG`, `ALLOWED_HOSTS` | Django basics |
| `DATABASE_URL` | PostgreSQL connection |
| `REDIS_URL`, `CELERY_BROKER_URL` | Redis for events and Celery |
| `PAYU_MERCHANT_KEY`, `PAYU_MERCHANT_SALT`, `PAYU_ENV`, `PAYU_BACKEND_URL` | PayU payments |
| `EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL` | Email (OTP, receipts) |
| `AZURE_STORAGE_CONNECTION_STRING` | Optional cloud media |

Frontend:

| Variable | Purpose |
| --- | --- |
| `VITE_API_BASE_URL` | API address for local dev (in production the API is on the same domain) |
| `VITE_SITE_URL` | Public site address used for SEO tags |

Never commit real `.env` files or passwords.

## Useful commands

| Command | What it does |
| --- | --- |
| `python manage.py setup_superuser` | Create the first super admin |
| `python manage.py seed_demo_data` | Demo shops and products (development only) |
| `python manage.py seed_banners` | Sample home banners |
| `python manage.py expire_orders` | Run order expiry now |
| `python manage.py check_admin_roles` | Check admin accounts |

## Guides for users

- `docs/guides/REC-Food-Student-Guide.pdf`: how students sign up, order, pay, pick up and print a bill
- `docs/guides/REC-Food-Officials-Guide.pdf`: for canteen and F&B officials: shops, products, orders, offers, reports

The source for both is in `docs/guides/source/`.

## Before go-live checklist

- [ ] Move to `food.rajalakshmi.org` (`apply-domain.sh`) and update the PayU return URLs
- [ ] Remove the demo accounts and the *Demo Canteen* shop
- [ ] Fix shop auto open/close to use IST instead of UTC (`api/tasks.py`)
- [ ] Test paper-bill printing on a real kiosk and a real network printer
- [ ] Set up off-server backups

---

REC Food, built for Rajalakshmi Engineering College.
