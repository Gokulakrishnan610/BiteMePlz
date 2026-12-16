"""
Order state changes that move money or stock. Each function locks the order
row first and re-checks its state, so the background job, the order list page
and a shop admin can never handle the same order twice (no double refunds).
"""
from __future__ import annotations

import logging

from django.db import transaction
from django.utils import timezone

from .inventory import broadcast_stock, credit_wallet, release_order_stock

logger = logging.getLogger(__name__)


def _payment_method(order) -> str | None:
    pr = order.payment_result if isinstance(order.payment_result, dict) else {}
    return pr.get('method') or pr.get('payment_method')


def refund_to_wallet(order, *, reason: str, description: str, tx_type: str = 'credit'):
    """Credit a paid order's amount back to the wallet once. Pass a locked order
    inside transaction.atomic(). Returns the new balance, or None if it was
    already refunded."""
    from .models import Transaction
    if Transaction.objects.filter(order=order, type__in=['credit', 'refund'],
                                  metadata__refund_once=True).exists():
        return None
    method = _payment_method(order) or 'balance'
    new_balance = credit_wallet(order.user_id, order.total_price)
    from .offers import release
    release(order)  # the coupon use comes back with the refund
    Transaction.objects.create(
        user_id=order.user_id, shop_id=order.shop_id, order=order, amount=order.total_price,
        type=tx_type, status='success',
        payment_method='balance' if method == 'balance' else f'refund_{method}',
        description=description,
        metadata={'reason': reason, 'refund_once': True, 'original_payment_method': method},
    )

    def _notify():
        try:
            from .tasks import send_wallet_update
            send_wallet_update(user_id=str(order.user_id), balance=float(new_balance),
                               change=float(order.total_price), transaction_type=reason)
        except Exception:
            pass

    transaction.on_commit(_notify)
    try:
        from .tasks import queue_order_email
        queue_order_email('refund', order.pk, reason)
    except Exception:
        pass
    return new_balance


def expire_paid_order(order_pk) -> bool:
    """Paid but never collected before expiry: mark expired, put stock back and
    refund to the wallet (once)."""
    from .models import Order, ShopLog
    now = timezone.now()
    with transaction.atomic():
        order = Order.objects.select_for_update().select_related('user').filter(pk=order_pk).first()
        if (not order or order.status != 'pending' or not order.is_paid or order.is_verified
                or not order.expires_at or order.expires_at >= now):
            return False
        # A paper bill may be printing right now: wait for that result instead of refunding.
        from .printing import has_active_job
        if order.bill_printed_at or has_active_job(order):
            return False
        order.status = 'expired'
        order.save(update_fields=['status', 'updated_at'])
        changed = release_order_stock(order)
        broadcast_stock(changed, order.shop_id)
        refund_to_wallet(order, reason='expiry_refund',
                         description=f'Order {order.order_id} expired, amount returned to wallet.')
        try:
            ShopLog.objects.create(
                shop_id=order.shop_id, action='order_expired', performed_by=None,
                details={'order_id': order.order_id, 'total_price': float(order.total_price),
                         'expired_at': now.isoformat(),
                         'customer_name': order.user.name if order.user else 'Unknown',
                         'payment_method': _payment_method(order) or 'unknown',
                         'was_paid': True, 'expiry_reason': 'QR validity expired'},
            )
        except Exception:
            pass
    return True


def expire_unpaid_order(order_pk, *, reason: str = 'payment_not_completed') -> bool:
    """Checkout was started but never paid: put the stock back, mark expired.
    The row is kept so a late gateway success can still be matched (and refunded)."""
    from .models import Order
    with transaction.atomic():
        order = Order.objects.select_for_update().filter(pk=order_pk).first()
        if not order or order.is_paid or order.status != 'pending':
            return False
        changed = release_order_stock(order)
        broadcast_stock(changed, order.shop_id)
        from .offers import release
        release(order)
        pr = order.payment_result if isinstance(order.payment_result, dict) else {}
        pr = {**pr, 'status': 'expired', 'expired_reason': reason}
        order.payment_result = pr
        order.status = 'expired'
        order.save(update_fields=['status', 'payment_result', 'updated_at'])
    return True
