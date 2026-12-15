"""
Offers (discounts) at checkout.

- The discount is always worked out on the server from the database prices.
- Coupon offers need the code; automatic offers (no code) apply by themselves and
  the best one for the cart wins.
- Usage limits are checked with the offer row locked, inside the order's
  transaction, so a rush cannot use an offer more often than allowed.
- The student always pays at least MIN_PAYABLE (PayU and the wallet need > 0).
- A refunded / expired / deleted order gives its offer use back.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from django.db.models import Q
from django.utils import timezone

MIN_PAYABLE = Decimal('1.00')
TWO = Decimal('0.01')


class OfferError(Exception):
    pass


def _money(v) -> Decimal:
    return Decimal(str(v)).quantize(TWO, rounding=ROUND_HALF_UP)


def live_offers(shop, now=None):
    """Active, in-date offers for this shop (its own + campus-wide)."""
    from .models import Offer
    now = now or timezone.now()
    return (Offer.objects.filter(is_active=True)
            .filter(Q(shop=shop) | Q(shop__isnull=True))
            .filter(Q(starts_at__isnull=True) | Q(starts_at__lte=now))
            .filter(Q(ends_at__isnull=True) | Q(ends_at__gt=now)))


def discount_for(offer, subtotal: Decimal) -> Decimal:
    subtotal = _money(subtotal)
    if subtotal < _money(offer.min_order_amount):
        return Decimal('0.00')
    if offer.discount_type == 'percent':
        d = subtotal * _money(offer.value) / Decimal('100')
    else:
        d = _money(offer.value)
    if offer.max_discount is not None:
        d = min(d, _money(offer.max_discount))
    d = min(d, subtotal - MIN_PAYABLE)  # always leave at least ₹1 to pay
    return max(Decimal('0.00'), _money(d))


def usage_problem(offer, user):
    """Reason the user can't use this offer any more, or None."""
    from .models import OfferRedemption
    if offer.usage_limit_total is not None and \
            OfferRedemption.objects.filter(offer=offer).count() >= offer.usage_limit_total:
        return 'This offer has been fully used up.'
    if offer.usage_limit_per_user is not None and user is not None and \
            OfferRedemption.objects.filter(offer=offer, user=user).count() >= offer.usage_limit_per_user:
        return "You've already used this offer."
    return None


def pick_offer(shop, user, subtotal: Decimal, code: str | None):
    """Return (offer or None, discount, message). Raises OfferError for a bad code."""
    subtotal = _money(subtotal)
    offers = live_offers(shop)
    code = (code or '').strip().upper()
    if code:
        offer = offers.filter(code__iexact=code).first()
        if not offer:
            raise OfferError('This coupon code is not valid for this shop.')
        if subtotal < _money(offer.min_order_amount):
            raise OfferError(f'Add items worth ₹{_money(offer.min_order_amount) - subtotal} more to use {code}.')
        problem = usage_problem(offer, user)
        if problem:
            raise OfferError(problem)
        d = discount_for(offer, subtotal)
        if d <= 0:
            raise OfferError('This coupon gives no discount on this cart.')
        return offer, d, f'{code} applied'
    best, best_d = None, Decimal('0.00')
    for offer in offers.filter(code=''):
        d = discount_for(offer, subtotal)
        if d > best_d and not usage_problem(offer, user):
            best, best_d = offer, d
    return best, best_d, (f'{best.title} applied automatically' if best else '')


def redeem(offer, user, order, subtotal: Decimal):
    """Inside the order's transaction: lock the offer, re-check limits, record the use.
    Returns the final discount (may be 0 if the offer ran out meanwhile)."""
    from .models import Offer, OfferRedemption
    locked = Offer.objects.select_for_update().get(pk=offer.pk)
    if not locked.is_active or usage_problem(locked, user):
        raise OfferError('This offer just ran out. Please review your cart.')
    d = discount_for(locked, subtotal)
    if d > 0:
        OfferRedemption.objects.create(offer=locked, user=user, order=order, discount=d)
    return d


def release(order):
    """Give the offer use back (refund / expiry / cancel)."""
    from .models import OfferRedemption
    OfferRedemption.objects.filter(order=order).delete()


def describe(offer) -> str:
    v = _money(offer.value)
    what = f'{v.normalize():f}% off' if offer.discount_type == 'percent' else f'₹{v.normalize():f} off'
    parts = [what]
    if offer.max_discount is not None and offer.discount_type == 'percent':
        parts.append(f'up to ₹{_money(offer.max_discount).normalize():f}')
    if _money(offer.min_order_amount) > 0:
        parts.append(f'on orders above ₹{_money(offer.min_order_amount).normalize():f}')
    return ' '.join(parts)
