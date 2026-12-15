"""
REC Food emails: one branded, mobile-friendly template for every message.

Table-based HTML with inline styles (works in Gmail, Outlook and phone mail apps),
always sent together with a plain-text version. Times are shown in IST.
"""
from __future__ import annotations

import html
import logging
from datetime import timezone as dt_timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.mail import EmailMultiAlternatives

logger = logging.getLogger(__name__)

BRAND = 'REC Food'
COLLEGE = 'Rajalakshmi Engineering College'
PURPLE = '#6d28d9'
PURPLE_DARK = '#4c1d95'
LOGO_URL = 'https://students.rajalakshmi.org/images/rec_logo.png'
IST = ZoneInfo('Asia/Kolkata')


def _site() -> str:
    return (getattr(settings, 'FRONTEND_URL', '') or '').rstrip('/')


def _e(v) -> str:
    return html.escape(str(v if v is not None else ''))


def _ist(dt) -> str:
    if not dt:
        return ''
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=dt_timezone.utc)
    return dt.astimezone(IST).strftime('%d %b %Y, %I:%M %p')


def _rs(v) -> str:
    return f"₹{Decimal(str(v or 0)).quantize(Decimal('0.01'))}"


# ------------------------------------------------------------------ layout pieces

def _button(label: str, url: str) -> str:
    return (f'<table role="presentation" cellpadding="0" cellspacing="0" style="margin:24px 0 8px"><tr>'
            f'<td style="border-radius:12px;background:{PURPLE}">'
            f'<a href="{_e(url)}" style="display:inline-block;padding:14px 28px;font-weight:700;font-size:15px;'
            f'color:#ffffff;text-decoration:none;border-radius:12px">{_e(label)}</a></td></tr></table>')


def _otp_box(otp: str, minutes: int = 6) -> str:
    spaced = '&nbsp;'.join(_e(c) for c in str(otp))
    return (f'<div style="margin:24px 0;padding:22px;border-radius:16px;background:#f5f3ff;border:1px dashed #c4b5fd;text-align:center">'
            f'<div style="font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:#6b7280;margin-bottom:8px">Your code</div>'
            f'<div style="font-family:SFMono-Regular,Menlo,Consolas,monospace;font-size:34px;font-weight:800;letter-spacing:.18em;color:{PURPLE_DARK}">{spaced}</div>'
            f'<div style="font-size:13px;color:#6b7280;margin-top:10px">Valid for {minutes} minutes · never share it with anyone</div></div>')


def _info_rows(rows) -> str:
    cells = ''.join(
        f'<tr><td style="padding:8px 0;color:#6b7280;font-size:14px">{_e(k)}</td>'
        f'<td style="padding:8px 0;text-align:right;color:#111827;font-size:14px;font-weight:600">{v}</td></tr>'
        for k, v in rows)
    return f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:8px 0 4px">{cells}</table>'


def _note(text: str, tone: str = 'info') -> str:
    bg, border, color = {'info': ('#eff6ff', '#bfdbfe', '#1e3a8a'), 'ok': ('#ecfdf5', '#a7f3d0', '#065f46'),
                         'warn': ('#fffbeb', '#fde68a', '#78350f')}[tone]
    return (f'<div style="margin:18px 0;padding:14px 16px;border-radius:12px;background:{bg};border:1px solid {border};'
            f'color:{color};font-size:14px;line-height:1.55">{text}</div>')


def _layout(title: str, preheader: str, body: str, footer_note: str = '') -> str:
    site = _site()
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light"><title>{_e(title)}</title></head>
<body style="margin:0;padding:0;background:#f3f0fa;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#111827">
<div style="display:none;max-height:0;overflow:hidden;opacity:0">{_e(preheader)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f3f0fa;padding:24px 12px"><tr><td align="center">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px">
  <tr><td style="border-radius:20px 20px 0 0;background:linear-gradient(135deg,{PURPLE} 0%,{PURPLE_DARK} 100%);background-color:{PURPLE};padding:26px 28px">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>
      <td style="vertical-align:middle"><div style="font-size:22px;font-weight:800;color:#ffffff;letter-spacing:-.01em">{BRAND}</div>
        <div style="font-size:12px;color:#ddd6fe;margin-top:2px">{COLLEGE}</div></td>
      <td align="right" style="vertical-align:middle"><span style="display:inline-block;background:#ffffff;border-radius:10px;padding:6px 8px">
        <img src="{LOGO_URL}" alt="REC" height="30" style="display:block;height:30px;width:auto;border:0"></span></td>
    </tr></table></td></tr>
  <tr><td style="background:#ffffff;padding:30px 28px 8px;border-left:1px solid #ede9fe;border-right:1px solid #ede9fe">
    {body}
  </td></tr>
  <tr><td style="background:#ffffff;padding:8px 28px 28px;border-radius:0 0 20px 20px;border:1px solid #ede9fe;border-top:0">
    <div style="border-top:1px solid #f1f0f5;padding-top:18px;font-size:12px;line-height:1.6;color:#6b7280">
      {footer_note}
      <div>Order from campus canteens and shops at <a href="{_e(site)}" style="color:{PURPLE};text-decoration:none;font-weight:600">{_e(site.replace('https://', '') or 'REC Food')}</a> — pay by wallet or UPI and skip the queue.</div>
      <div style="margin-top:6px">This is an automatic email from {BRAND}, {COLLEGE}, Thandalam, Chennai 602105. Please don't reply to it.</div>
    </div></td></tr>
</table></td></tr></table></body></html>"""


def _send(to: str, subject: str, html_body: str, text_body: str) -> bool:
    try:
        msg = EmailMultiAlternatives(subject=subject, body=text_body, from_email=settings.DEFAULT_FROM_EMAIL, to=[to])
        msg.attach_alternative(html_body, 'text/html')
        msg.send(fail_silently=False)
        return True
    except Exception as exc:  # never break the request because of email
        logger.error('Email "%s" failed: %s', subject, exc)
        return False


def _hi(name: str) -> str:
    first = (name or '').strip().split(' ')[0] or 'there'
    return f'<p style="margin:0 0 6px;font-size:15px;color:#374151">Hi {_e(first)},</p>'


# ------------------------------------------------------------------ account emails

def send_verification_otp(email: str, name: str, otp: str, resend: bool = False) -> bool:
    title = 'Your new verification code' if resend else 'Verify your email'
    body = (_hi(name)
            + f'<h1 style="margin:0 0 10px;font-size:24px;color:#111827">{title}</h1>'
            + '<p style="margin:0;font-size:15px;line-height:1.6;color:#374151">'
            + ('Here is a fresh code. Your earlier code no longer works.' if resend else
               f'Welcome to {BRAND}! Enter this code on the sign-up screen to finish creating your account.')
            + '</p>' + _otp_box(otp)
            + _note("Didn't try to sign up? You can ignore this email — no account is created without the code.", 'info'))
    text = (f'{BRAND} — {title}\n\nHi {name or "there"},\n\nYour code: {otp}\nValid for 6 minutes. Never share it.\n\n'
            f"Didn't try to sign up? Ignore this email.\n\n{BRAND} · {COLLEGE}")
    return _send(email, f'{otp} is your {BRAND} code', _layout(title, f'Your {BRAND} code is {otp}', body), text)


def send_password_reset_otp(email: str, name: str, otp: str) -> bool:
    body = (_hi(name)
            + '<h1 style="margin:0 0 10px;font-size:24px;color:#111827">Reset your password</h1>'
            + '<p style="margin:0;font-size:15px;line-height:1.6;color:#374151">We got a request to reset the password of your '
            + f'{BRAND} account. Enter this code to choose a new password.</p>' + _otp_box(otp)
            + _note("<b>Didn't ask for this?</b> Ignore this email — your password stays the same. If you keep getting these, "
                    'tell the canteen office: someone may be trying to get into your account.', 'warn'))
    text = (f'{BRAND} — Reset your password\n\nHi {name or "there"},\n\nPassword reset code: {otp}\nValid for 6 minutes.\n\n'
            f"Didn't ask for this? Ignore this email; your password stays the same.\n\n{BRAND} · {COLLEGE}")
    return _send(email, f'{otp} is your {BRAND} password reset code', _layout('Reset your password', f'Password reset code {otp}', body), text)


def send_welcome(email: str, name: str) -> bool:
    site = _site()
    steps = ''.join(
        f'<tr><td style="padding:10px 12px 10px 0;vertical-align:top"><div style="width:30px;height:30px;border-radius:50%;background:#f5f3ff;'
        f'color:{PURPLE};font-weight:800;text-align:center;line-height:30px">{i}</div></td>'
        f'<td style="padding:10px 0;font-size:14px;line-height:1.55;color:#374151"><b style="color:#111827">{_e(t)}</b><br>{_e(d)}</td></tr>'
        for i, (t, d) in enumerate([
            ('Pick a shop', 'See every canteen and campus shop, what’s in stock, and today’s deals.'),
            ('Pay in seconds', 'Use your REC wallet or UPI / cards. Offers apply automatically.'),
            ('Skip the queue', 'Show your order number at the counter. Made-to-order food? Watch it get cooked live.'),
        ], start=1))
    body = (_hi(name)
            + f'<h1 style="margin:0 0 10px;font-size:24px;color:#111827">Welcome to {BRAND} 🎉</h1>'
            + '<p style="margin:0 0 8px;font-size:15px;line-height:1.6;color:#374151">Your account is ready. Here’s how it works:</p>'
            + f'<table role="presentation" cellpadding="0" cellspacing="0">{steps}</table>'
            + _button('Start ordering', site + '/')
            + _note('Not collected in time? The full amount goes back to your REC wallet automatically.', 'ok'))
    text = (f'Welcome to {BRAND}!\n\n1. Pick a shop\n2. Pay by wallet or UPI\n3. Show your order number at the counter\n\n'
            f'Start ordering: {site}/\n\n{BRAND} · {COLLEGE}')
    return _send(email, f'Welcome to {BRAND}, {(name or "").split(" ")[0] or "friend"}!', _layout(f'Welcome to {BRAND}', 'Your account is ready — order without the queue.', body), text)


# ------------------------------------------------------------------ order emails

def _items_table(order) -> str:
    rows = ''
    for it in (order.order_items or []):
        qty = int(it.get('quantity') or 0)
        price = Decimal(str(it.get('price') or 0))
        rows += (f'<tr><td style="padding:10px 0;border-bottom:1px solid #f3f4f6;font-size:14px;color:#111827">{_e(it.get("name"))}'
                 f'<span style="color:#6b7280"> × {qty}</span></td>'
                 f'<td style="padding:10px 0;border-bottom:1px solid #f3f4f6;text-align:right;font-size:14px;color:#111827">{_rs(price * qty)}</td></tr>')
    subtotal = order.subtotal if order.subtotal is not None else order.total_price
    rows += f'<tr><td style="padding:12px 0 4px;font-size:14px;color:#6b7280">Item total</td><td style="padding:12px 0 4px;text-align:right;font-size:14px;color:#6b7280">{_rs(subtotal)}</td></tr>'
    if order.discount_amount and Decimal(str(order.discount_amount)) > 0:
        label = f'Offer ({_e(order.offer_code)})' if order.offer_code else f'Offer: {_e(order.offer_title)}'
        rows += f'<tr><td style="padding:4px 0;font-size:14px;color:#047857">{label}</td><td style="padding:4px 0;text-align:right;font-size:14px;color:#047857">− {_rs(order.discount_amount)}</td></tr>'
    rows += (f'<tr><td style="padding:10px 0 0;font-size:16px;font-weight:800;color:#111827;border-top:1px dashed #e5e7eb">Paid</td>'
             f'<td style="padding:10px 0 0;text-align:right;font-size:16px;font-weight:800;color:#111827;border-top:1px dashed #e5e7eb">{_rs(order.total_price)}</td></tr>')
    return f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:18px 0 6px">{rows}</table>'


def _method(order) -> str:
    m = (order.payment_result or {}).get('method') if isinstance(order.payment_result, dict) else ''
    return {'balance': 'REC Wallet', 'payu': 'UPI / Card (PayU)', 'razorpay': 'Razorpay'}.get(m or '', 'Online')


def send_order_confirmation(order) -> bool:
    site = _site()
    made_to_order = bool(order.flow_stages)
    saved = Decimal(str(order.discount_amount or 0))
    body = (_hi(order.user.name)
            + f'<h1 style="margin:0 0 6px;font-size:24px;color:#111827">Order confirmed ✅</h1>'
            + f'<p style="margin:0;font-size:15px;line-height:1.6;color:#374151"><b>{_e(order.shop.name)}</b> has your order.</p>'
            + f'<div style="margin:20px 0;padding:18px;border-radius:16px;background:#f5f3ff;text-align:center">'
              f'<div style="font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:#6b7280">Order number</div>'
              f'<div style="font-size:28px;font-weight:800;color:{PURPLE_DARK};letter-spacing:.04em;margin-top:4px">#{_e(order.order_id)}</div>'
              f'<div style="font-size:13px;color:#6b7280;margin-top:6px">Show this at the counter to collect your food</div></div>'
            + (_note(f'🎉 You saved <b>{_rs(saved)}</b> on this order.', 'ok') if saved > 0 else '')
            + _items_table(order)
            + _info_rows([('Paid with', _e(_method(order))), ('Placed on', _e(_ist(order.paid_at or order.created_at))),
                          ('Collect by', _e(_ist(order.expires_at)))])
            + (_note('🍳 This is made to order. We’ll email you when it’s ready, and you can watch each step live on the order page.', 'info')
               if made_to_order else '')
            + _button('Track your order', f'{site}/order/{order.id}')
            + _note('Not collected in time? The full amount goes back to your REC wallet automatically. '
                    'Once your order is handed over it can’t be refunded.', 'warn'))
    lines = '\n'.join(f"- {it.get('name')} x {it.get('quantity')}" for it in (order.order_items or []))
    text = (f'Order confirmed — #{order.order_id}\n\n{order.shop.name} has your order.\n\n{lines}\n\n'
            + (f'You saved {_rs(saved)}\n' if saved > 0 else '')
            + f'Paid: {_rs(order.total_price)} ({_method(order)})\nCollect by: {_ist(order.expires_at)}\n\n'
              f'Track: {site}/order/{order.id}\n\n{BRAND} · {COLLEGE}')
    return _send(order.user.email, f'Order #{order.order_id} confirmed · {order.shop.name}',
                 _layout('Order confirmed', f'#{order.order_id} — {order.shop.name} has your order', body), text)


def send_order_ready(order) -> bool:
    site = _site()
    body = (_hi(order.user.name)
            + '<h1 style="margin:0 0 6px;font-size:24px;color:#111827">Your food is ready 🔔</h1>'
            + f'<p style="margin:0;font-size:15px;line-height:1.6;color:#374151">Head to <b>{_e(order.shop.name)}</b> and show order '
              f'<b>#{_e(order.order_id)}</b> at the counter.</p>'
            + _info_rows([('Collect by', _e(_ist(order.expires_at)))])
            + _button('Open my order', f'{site}/order/{order.id}'))
    text = (f'Your food is ready!\n\nGo to {order.shop.name} and show order #{order.order_id}.\nCollect by {_ist(order.expires_at)}.\n\n'
            f'{site}/order/{order.id}\n\n{BRAND} · {COLLEGE}')
    return _send(order.user.email, f'🔔 Order #{order.order_id} is ready to collect', _layout('Your food is ready', f'Order #{order.order_id} is ready at {order.shop.name}', body), text)


def send_refund(order, reason: str) -> bool:
    site = _site()
    why = {'expiry_refund': 'Your order was not collected before it expired.',
           'admin_reject': 'The shop could not complete your order.',
           'late_payment_refund': 'Your payment arrived after the items sold out.'}.get(reason, 'Your order was cancelled.')
    body = (_hi(order.user.name)
            + '<h1 style="margin:0 0 6px;font-size:24px;color:#111827">Refund added to your wallet</h1>'
            + f'<p style="margin:0;font-size:15px;line-height:1.6;color:#374151">{_e(why)}</p>'
            + f'<div style="margin:20px 0;padding:18px;border-radius:16px;background:#ecfdf5;text-align:center">'
              f'<div style="font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:#065f46">Refunded</div>'
              f'<div style="font-size:30px;font-weight:800;color:#047857;margin-top:4px">{_rs(order.total_price)}</div>'
              f'<div style="font-size:13px;color:#065f46;margin-top:6px">to your REC wallet · order #{_e(order.order_id)}</div></div>'
            + '<p style="margin:0;font-size:14px;line-height:1.6;color:#374151">You can use it right away on your next order.</p>'
            + _button('Order again', site + '/'))
    text = (f'Refund added to your wallet\n\n{why}\n{_rs(order.total_price)} is back in your REC wallet (order #{order.order_id}).\n\n'
            f'{site}/\n\n{BRAND} · {COLLEGE}')
    return _send(order.user.email, f'{_rs(order.total_price)} refunded to your REC wallet', _layout('Refund added', f'{_rs(order.total_price)} is back in your wallet', body), text)
