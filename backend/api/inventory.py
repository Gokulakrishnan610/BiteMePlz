"""
Race-safe helpers for stock, wallet balance and order numbers.

Every place that changes stock or a wallet balance must go through here.
All writes are single SQL UPDATEs (F() expressions), so two requests that
arrive at the same moment can never overwrite each other's change.
Call these inside `transaction.atomic()` when several changes must succeed
or fail together.
"""
from __future__ import annotations

import logging
import re
import uuid
from decimal import Decimal, ROUND_HALF_UP
from typing import Iterable

from django.db import transaction
from django.db.models import F
from django.utils import timezone
from rest_framework import serializers

logger = logging.getLogger(__name__)

MAX_QTY_PER_ITEM = 50
MAX_ITEMS_PER_ORDER = 30
TWO_PLACES = Decimal('0.01')


class InsufficientBalance(Exception):
    pass


def money(value) -> Decimal:
    return Decimal(str(value)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


# --------------------------------------------------------------------------- wallet

def credit_wallet(user_id, amount) -> Decimal:
    """Add money to a wallet atomically. Returns the new balance."""
    from .models import User
    amount = money(amount)
    if amount <= 0:
        raise ValueError('credit amount must be positive')
    User.objects.filter(pk=user_id).update(balance=F('balance') + amount)
    return User.objects.filter(pk=user_id).values_list('balance', flat=True).get()


def debit_wallet(user_id, amount) -> Decimal:
    """Take money from a wallet atomically; never goes below zero.

    Raises InsufficientBalance if the wallet does not hold enough.
    Returns the new balance.
    """
    from .models import User
    amount = money(amount)
    if amount <= 0:
        raise ValueError('debit amount must be positive')
    updated = User.objects.filter(pk=user_id, balance__gte=amount).update(balance=F('balance') - amount)
    if updated != 1:
        raise InsufficientBalance()
    return User.objects.filter(pk=user_id).values_list('balance', flat=True).get()


# --------------------------------------------------------------------------- order items

def validate_cart(order_items, shop_id=None):
    """Check the cart against the database. Prices ALWAYS come from the database,
    never from the phone.

    Returns (shop, lines, total) where lines is a list of
    {'product': Product, 'quantity': int, 'unit_price': Decimal}.
    """
    from .models import Product, Shop

    if not isinstance(order_items, list) or not order_items:
        raise serializers.ValidationError('Order items are required.')
    if len(order_items) > MAX_ITEMS_PER_ORDER:
        raise serializers.ValidationError(f'At most {MAX_ITEMS_PER_ORDER} different items per order.')

    wanted: dict[str, int] = {}
    for raw in order_items:
        if not isinstance(raw, dict):
            raise serializers.ValidationError('Invalid order item.')
        pid = raw.get('product_id') or raw.get('product') or raw.get('id')
        try:
            pid = str(uuid.UUID(str(pid)))
        except Exception:
            raise serializers.ValidationError('Invalid product id.')
        try:
            qty = int(raw.get('quantity'))
        except Exception:
            raise serializers.ValidationError('Invalid quantity.')
        if qty < 1 or qty > MAX_QTY_PER_ITEM:
            raise serializers.ValidationError(f'Quantity must be between 1 and {MAX_QTY_PER_ITEM}.')
        wanted[pid] = wanted.get(pid, 0) + qty
        if wanted[pid] > MAX_QTY_PER_ITEM:
            raise serializers.ValidationError(f'Quantity must be between 1 and {MAX_QTY_PER_ITEM}.')

    products = {str(p.id): p for p in Product.objects.select_related('shop').filter(id__in=wanted.keys())}
    missing = [pid for pid in wanted if pid not in products]
    if missing:
        raise serializers.ValidationError(f'Product with ID {missing[0]} does not exist.')

    shop_ids = {str(p.shop_id) for p in products.values()}
    if len(shop_ids) != 1:
        raise serializers.ValidationError('All items must come from the same shop.')
    target_shop_id = shop_ids.pop()
    if shop_id and str(shop_id) != target_shop_id:
        raise serializers.ValidationError('Items do not belong to this shop.')

    shop = Shop.objects.get(id=target_shop_id)
    if getattr(shop, 'is_active', True) is False:
        raise serializers.ValidationError(f'{shop.name} is not taking orders right now.')

    lines = []
    total = Decimal('0.00')
    for pid, qty in wanted.items():
        product = products[pid]
        if not product.is_available:
            raise serializers.ValidationError(f'{product.name} is not available right now.')
        unit_price = money(product.price)
        if unit_price <= 0:
            raise serializers.ValidationError(f'{product.name} has no valid price.')
        lines.append({'product': product, 'quantity': qty, 'unit_price': unit_price})
        total += unit_price * qty
    return shop, lines, money(total)


def reserve_stock(lines) -> None:
    """Take stock for the given lines. Must run inside transaction.atomic().

    Products are updated in a fixed order (by id) so two orders can never
    deadlock each other. Raises ValidationError if any item is short.
    """
    from .models import Product
    for line in sorted(lines, key=lambda l: str(l['product'].id)):
        product = line['product']
        if product.stock_mode != 'stock':
            continue
        updated = Product.objects.filter(id=product.id, stock__gte=line['quantity']).update(
            stock=F('stock') - line['quantity']
        )
        if updated != 1:
            current = Product.objects.filter(id=product.id).values_list('stock', flat=True).first()
            raise serializers.ValidationError(
                f'Not enough stock for {product.name}. Available: {current or 0}'
            )


def order_lines(order) -> list[dict]:
    """Turn the stored order_items JSON back into lines (product + quantity)."""
    from .models import Product
    qty_by_pid: dict[str, int] = {}
    for item in (order.order_items or []):
        pid = item.get('product_id')
        try:
            qty = int(item.get('quantity') or 0)
        except Exception:
            qty = 0
        if pid and qty > 0:
            qty_by_pid[str(pid)] = qty_by_pid.get(str(pid), 0) + qty
    products = {str(p.id): p for p in Product.objects.filter(id__in=qty_by_pid.keys())}
    return [
        {'product': products[pid], 'quantity': qty, 'unit_price': money(products[pid].price)}
        for pid, qty in qty_by_pid.items() if pid in products
    ]


def release_order_stock(order) -> list[str]:
    """Give an order's reserved stock back (only once). Pass a row-locked order
    inside transaction.atomic(). Returns the product ids that changed."""
    from .models import Order, Product
    if not getattr(order, 'stock_reserved', False):
        return []
    changed = []
    for line in sorted(order_lines(order), key=lambda l: str(l['product'].id)):
        if line['product'].stock_mode == 'stock':
            Product.objects.filter(id=line['product'].id).update(stock=F('stock') + line['quantity'])
            changed.append(str(line['product'].id))
    Order.objects.filter(pk=order.pk).update(stock_reserved=False)
    order.stock_reserved = False
    return changed


def try_reserve_order_stock(order) -> bool:
    """Re-take stock for an order whose stock was released (e.g. a late payment).
    Returns False if the stock is no longer there."""
    from .models import Order
    if getattr(order, 'stock_reserved', False):
        return True
    try:
        with transaction.atomic():
            reserve_stock(order_lines(order))
            Order.objects.filter(pk=order.pk).update(stock_reserved=True)
            order.stock_reserved = True
            return True
    except serializers.ValidationError:
        return False


def broadcast_stock(product_ids: Iterable[str], shop_id) -> None:
    """Tell open pages about new stock levels (after the transaction commits)."""
    from .models import Product
    ids = list(product_ids)
    if not ids:
        return

    def _send():
        try:
            from .websocket_utils import broadcast_stock_update
            for pid, stock in Product.objects.filter(id__in=ids).values_list('id', 'stock'):
                broadcast_stock_update(product_id=str(pid), stock=int(stock), shop_id=str(shop_id))
        except Exception as exc:  # never break an order because of a live update
            logger.warning('stock broadcast failed: %s', exc)

    transaction.on_commit(_send)


# --------------------------------------------------------------------------- order numbers

_TOKEN_RE = re.compile(r'^(\d{8})-(\d+)$')


def _redis():
    from .event_bus import _get_redis
    return _get_redis()


def next_order_id() -> str:
    """Daily order number like 20261215-0042, unique even during a rush.

    Uses one atomic Redis counter per day. If Redis is down it falls back to a
    random suffix (still unique thanks to the unique index on order_id).
    """
    from .models import Order
    today = timezone.localdate()
    day = today.strftime('%Y%m%d')
    key = f'rec_kiosk:order_seq:{day}'
    r = _redis()
    if r is not None:
        try:
            if not r.exists(key):
                # Start after the highest number already used today (e.g. after a Redis restart).
                highest = 0
                for oid in Order.objects.filter(order_id__startswith=f'{day}-').values_list('order_id', flat=True):
                    m = _TOKEN_RE.match(oid or '')
                    if m:
                        highest = max(highest, int(m.group(2)))
                r.set(key, highest, nx=True, ex=3 * 86400)
            return f'{day}-{int(r.incr(key)):04d}'
        except Exception as exc:
            logger.warning('order counter in Redis failed, using random id: %s', exc)
    return f'{day}-R{uuid.uuid4().hex[:6].upper()}'


def order_expiry(shop):
    from datetime import timedelta
    qr_expiry = timezone.now() + timedelta(minutes=shop.qr_validity_minutes)
    if shop.final_validity_time and qr_expiry > shop.final_validity_time:
        return shop.final_validity_time
    return qr_expiry


def items_json(lines, shop) -> list[dict]:
    return [
        {
            'product_id': str(l['product'].id),
            'name': l['product'].name,
            'image': l['product'].image,
            'is_bought': False,
            'price': str(l['unit_price']),
            'quantity': l['quantity'],
            'made_to_order': bool(shop.order_flow_enabled and l['product'].made_to_order),
            'shop_id': str(shop.id),
            'shop_name': shop.name,
        }
        for l in lines
    ]
