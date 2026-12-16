"""One-time paper bills on thermal printers (print stations).

Flow: a student picks a print station -> a PrintJob is queued -> it is delivered
  * network station: by a Celery task, raw ESC/POS over TCP (port 9100)
  * kiosk station:   the kiosk's /print-station page fetches it and prints over WebUSB
-> the deliverer reports success -> the order is marked as handed over by paper bill.
A failed or timed-out job changes nothing, so the student can try again.
"""
import base64
import hashlib
import secrets
import socket
import unicodedata
from datetime import timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.db import transaction
from django.utils import timezone

IST = ZoneInfo('Asia/Kolkata')
JOB_TIMEOUT = timedelta(seconds=90)     # queued/sending longer than this = failed
KIOSK_ONLINE = timedelta(seconds=45)    # kiosk polls every ~15 s
ACTIVE = ('queued', 'sending')


class PrintError(Exception):
    pass


# ----------------------------------------------------------------------------- ESC/POS

ESC, GS = b'\x1b', b'\x1d'
INIT = ESC + b'@'
LEFT, CENTER = ESC + b'a\x00', ESC + b'a\x01'
BOLD_ON, BOLD_OFF = ESC + b'E\x01', ESC + b'E\x00'
NORMAL, DOUBLE, TALL = GS + b'!\x00', GS + b'!\x11', GS + b'!\x01'
CUT = GS + b'V\x42\x03'   # feed a little and partial cut (ignored by printers without a cutter)


def _ascii(text) -> str:
    text = str(text or '').replace('₹', 'Rs.').replace('–', '-').replace('—', '-').replace('×', 'x')
    return unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode('ascii')


class Ticket:
    def __init__(self, width_mm: int):
        self.cols = 48 if width_mm >= 80 else 32
        self.buf = bytearray(INIT)

    def raw(self, b: bytes):
        self.buf += b
        return self

    def line(self, text='', *, center=False, bold=False, size=NORMAL):
        self.buf += (CENTER if center else LEFT) + size + (BOLD_ON if bold else b'')
        self.buf += _ascii(text).encode('ascii') + b'\n'
        self.buf += NORMAL + BOLD_OFF + LEFT
        return self

    def wrap(self, text, **kw):
        words, cur = _ascii(text).split(), ''
        for w in words:
            if len(cur) + len(w) + (1 if cur else 0) > self.cols:
                self.line(cur, **kw)
                cur = w[:self.cols]
            else:
                cur = f'{cur} {w}' if cur else w[:self.cols]
        if cur:
            self.line(cur, **kw)
        return self

    def pair(self, left, right, bold=False):
        left, right = _ascii(left), _ascii(right)
        room = self.cols - len(right) - 1
        if len(left) > room:
            self.line(left[:self.cols])
            left = ''
        return self.line(left.ljust(room) + ' ' + right, bold=bold)

    def rule(self, ch='-'):
        return self.line(ch * self.cols)

    def bytes(self) -> bytes:
        return bytes(self.buf + b'\n\n\n' + CUT)


def _money(v) -> str:
    return f'Rs.{Decimal(v or 0):.2f}'


def bill_bytes(order, station, *, reprint=False) -> bytes:
    t = Ticket(station.paper_width)
    t.line('REC Food', center=True, bold=True, size=DOUBLE)
    t.line('Rajalakshmi Engineering College', center=True)
    t.line(order.shop.name, center=True, bold=True)
    t.rule('=')
    t.line('ORDER', center=True)
    num = order.order_id.split('-')[-1] if '-' in order.order_id else order.order_id
    t.line(f'#{num}', center=True, bold=True, size=DOUBLE)
    t.line(order.order_id, center=True)
    t.rule()
    paid = timezone.localtime(order.paid_at or order.created_at, IST)
    t.pair('Date', paid.strftime('%d/%m/%Y %I:%M %p'))
    t.pair('Name', (order.user.name or '')[:t.cols - 6])
    if order.user.roll_no:
        t.pair('Roll no', order.user.roll_no)
    t.rule()
    for it in order.order_items or []:
        qty = int(it.get('quantity') or 1)
        price = Decimal(str(it.get('price') or 0))
        t.pair(f"{qty} x {it.get('name', 'Item')}", _money(price * qty))
    t.rule()
    if order.discount_amount and order.discount_amount > 0:
        t.pair('Item total', _money(order.subtotal or order.total_price + order.discount_amount))
        t.pair(f"Offer ({order.offer_code or order.offer_title or 'discount'})"[:t.cols - 12], '-' + _money(order.discount_amount))
    t.pair('PAID', _money(order.total_price), bold=True)
    method = (order.payment_result or {}).get('method')
    t.pair('Paid by', 'UPI/Card (PayU)' if method == 'payu' else 'REC Wallet')
    t.rule('=')
    if reprint:
        t.line('DUPLICATE (REPRINT)', center=True, bold=True, size=TALL)
    else:
        t.line('PAPER BILL', center=True, bold=True, size=TALL)
        t.line('One-time print', center=True)
    t.line('Give this bill at the counter', center=True)
    t.line('to collect your order.', center=True)
    t.rule()
    now = timezone.localtime(timezone.now(), IST)
    t.line(f"Printed {now.strftime('%d/%m %I:%M %p')}", center=True)
    t.line(f'at {station.name}', center=True)
    return t.bytes()


def test_bytes(station) -> bytes:
    t = Ticket(station.paper_width)
    t.line('REC Food', center=True, bold=True, size=DOUBLE)
    t.line('PRINTER TEST', center=True, bold=True)
    t.rule()
    t.line(station.name, center=True)
    if station.location:
        t.line(station.location, center=True)
    t.line(timezone.localtime(timezone.now(), IST).strftime('%d/%m/%Y %I:%M:%S %p'), center=True)
    t.rule()
    t.line('1234567890' * 5)  # shows where the line wraps
    t.line('Not a bill', center=True)
    return t.bytes()


# ----------------------------------------------------------------------------- stations

def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_token() -> str:
    return secrets.token_urlsafe(32)


def new_pairing_code() -> str:
    return f'{secrets.randbelow(10**6):06d}'


def network_reachable(station, timeout=1.5) -> bool:
    from django.core.cache import cache
    key = f'print:reach:{station.pk}:{station.host}:{station.port}'
    hit = cache.get(key)
    if hit is not None:
        return hit
    try:
        with socket.create_connection((station.host, station.port), timeout=timeout):
            ok = True
    except OSError:
        ok = False
    cache.set(key, ok, 30)
    return ok


def is_online(station) -> bool:
    if not station.is_active:
        return False
    if station.kind == 'kiosk':
        return bool(station.token_hash and station.last_seen_at and timezone.now() - station.last_seen_at < KIOSK_ONLINE)
    return bool(station.host) and network_reachable(station)


# ----------------------------------------------------------------------------- jobs

def expire_stale_jobs(**filters) -> None:
    from .models import PrintJob
    cutoff = timezone.now() - JOB_TIMEOUT
    PrintJob.objects.filter(status__in=ACTIVE, created_at__lt=cutoff, **filters).update(
        status='failed', error='The printer did not answer in time.', finished_at=timezone.now())


def has_active_job(order) -> bool:
    from .models import PrintJob
    expire_stale_jobs(order=order)
    return PrintJob.objects.filter(order=order, status__in=ACTIVE).exists()


def _dispatch(job):
    if job.station.kind == 'network':
        from .tasks import deliver_network_print
        transaction.on_commit(lambda: deliver_network_print.delay(str(job.pk)))


def queue_bill(order_pk, station, user):
    """Student's one-time paper bill. Raises PrintError with a friendly message."""
    from .models import Order, PrintJob
    if not is_online(station):
        raise PrintError('This printer is offline right now. Please choose another one.')
    with transaction.atomic():
        order = (Order.objects.select_for_update().select_related('user', 'shop')
                 .filter(pk=order_pk, user=user).first())
        if not order:
            raise PrintError('Order not found.')
        if order.bill_printed_at:
            raise PrintError('The paper bill for this order was already printed.')
        if not order.is_paid or order.status != 'pending' or order.is_verified:
            raise PrintError('Only paid orders that are not yet collected can be printed.')
        if order.expires_at and order.expires_at < timezone.now() + timedelta(minutes=1):
            raise PrintError('This order has expired.')
        if has_active_job(order):
            raise PrintError('Your bill is already printing. Please wait.')
        job = PrintJob.objects.create(station=station, order=order, kind='bill', requested_by=user,
                                      payload=base64.b64encode(bill_bytes(order, station)).decode())
        _dispatch(job)
    return job


def queue_reprint(order, station, user):
    from .models import PrintJob
    with transaction.atomic():
        job = PrintJob.objects.create(station=station, order=order, kind='reprint', requested_by=user,
                                      payload=base64.b64encode(bill_bytes(order, station, reprint=True)).decode())
        _dispatch(job)
    return job


def queue_test(station, user):
    from .models import PrintJob
    with transaction.atomic():
        job = PrintJob.objects.create(station=station, kind='test', requested_by=user,
                                      payload=base64.b64encode(test_bytes(station)).decode())
        _dispatch(job)
    return job


def finish_job(job_pk, ok: bool, error: str = '') -> str:
    """Record the result once. A printed student bill marks the order as handed over."""
    from .models import Order, PrintJob, ShopLog
    from .event_bus import publish_order_update
    with transaction.atomic():
        job = PrintJob.objects.select_for_update().select_related('station').filter(pk=job_pk).first()
        if not job or job.status not in ACTIVE:
            return job.status if job else 'missing'
        now = timezone.now()
        job.status, job.finished_at = ('done' if ok else 'failed'), now
        job.error = '' if ok else (error or 'Printing failed.')[:200]
        job.save(update_fields=['status', 'finished_at', 'error'])
        job.station.last_error = '' if ok else job.error
        job.station.save(update_fields=['last_error', 'updated_at'])
        order = None
        if ok and job.kind == 'bill' and job.order_id:
            order = Order.objects.select_for_update().select_related('user', 'shop').get(pk=job.order_id)
            if not order.bill_printed_at:
                order.bill_printed_at = now
                order.bill_station = job.station
                if not order.is_verified:
                    order.is_verified, order.verified_at = True, now
                if order.status == 'pending':
                    order.status = 'completed'
                order.save(update_fields=['bill_printed_at', 'bill_station', 'is_verified', 'verified_at', 'status', 'updated_at'])
                ShopLog.objects.create(shop=order.shop, action='order_verified', performed_by=None, details={
                    'order_id': order.order_id, 'total_price': float(order.total_price), 'verified_at': now.isoformat(),
                    'method': 'paper_bill', 'print_station': job.station.name,
                    'customer_name': order.user.name if order.user else 'Unknown'})
    if order is not None:
        try:
            publish_order_update(order, 'bill_printed')
        except Exception:
            pass
    return job.status


def send_to_network_printer(station, data: bytes) -> None:
    """Raw ESC/POS over TCP. Checks the paper sensor first when the printer answers."""
    with socket.create_connection((station.host, station.port), timeout=4) as s:
        s.settimeout(1.5)
        try:
            s.sendall(b'\x10\x04\x04')       # DLE EOT 4: paper roll sensor status
            st = s.recv(1)
            if st and st[0] & 0x60:
                raise PrintError('Printer is out of paper.')
        except socket.timeout:
            pass                             # printer does not report status; just print
        s.settimeout(8)
        s.sendall(data)
