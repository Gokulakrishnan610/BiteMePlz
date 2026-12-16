from celery import shared_task
from django.utils import timezone
import logging
logger = logging.getLogger(__name__)
from api.models import Order, Transaction, Product
try:
    from asgiref.sync import async_to_sync  # type: ignore
    from channels.layers import get_channel_layer  # type: ignore
    _channels_available = True
except Exception:
    _channels_available = False
from django.db import transaction as db_transaction
from django.conf import settings
from api.models import ShopLog
from api.models import Shop
from datetime import datetime

@shared_task(name='api.tasks.manage_shop_hours')
def manage_shop_hours():
    """Automatically open/close shops based on their configured hours"""
    now = timezone.now()
    current_time = now.time()
    
    # Get all active shops
    shops = Shop.objects.filter(is_active=True)
    
    for shop in shops:
        try:
            if shop.final_validity_time:
                # Convert final_validity_time to time object if it's a datetime
                if isinstance(shop.final_validity_time, datetime):
                    closing_time = shop.final_validity_time.time()
                else:
                    closing_time = shop.final_validity_time
                
                # Check if shop should be open or closed
                should_be_open = current_time < closing_time
                
                # Update shop status if it differs from current state
                if shop.is_open != should_be_open:
                    old_status = shop.is_open
                    shop.is_open = should_be_open
                    shop.save()
                    
                    # Log the automatic status change
                    action = 'shop_auto_opened' if should_be_open else 'shop_auto_closed'
                    ShopLog.objects.create(
                        shop=shop,
                        action=action,
                        performed_by=None,  # System action
                        details={
                            'old_status': 'closed' if old_status else 'open',
                            'new_status': 'open' if should_be_open else 'closed',
                            'time_checked': now.isoformat(),
                            'closing_time': closing_time.isoformat(),
                            'reason': 'Automatic time-based operation'
                        }
                    )
                    
        except Exception as e:
            # Log error but continue with other shops
            print(f"Error managing shop hours for {shop.name}: {str(e)}")
            continue

@shared_task(name='api.tasks.expire_orders_and_handle_refund')
def expire_orders_and_handle_refund():
    """Every minute: expire paid-but-uncollected orders (stock back + wallet refund once)
    and abandoned unpaid checkouts (stock back). Each order is locked while handled,
    so this can safely run while students and shop admins use the app."""
    from datetime import timedelta
    from .order_ops import expire_paid_order, expire_unpaid_order
    now = timezone.now()
    done = 0
    for pk in Order.objects.filter(expires_at__lt=now, status='pending', is_paid=True,
                                   is_verified=False).values_list('pk', flat=True)[:2000]:
        try:
            done += bool(expire_paid_order(pk))
        except Exception as exc:
            logger.error('expire paid order %s failed: %s', pk, exc)
    # Unpaid balance/other checkouts that never completed (gateway orders are handled by
    # cleanup_and_reconcile_pending_orders, which asks PayU first).
    stale = now - timedelta(minutes=20)
    for pk in (Order.objects.filter(is_paid=False, status='pending', created_at__lt=stale)
               .exclude(payment_result__method='payu').values_list('pk', flat=True)[:2000]):
        try:
            done += bool(expire_unpaid_order(pk))
        except Exception as exc:
            logger.error('expire unpaid order %s failed: %s', pk, exc)
    return done


def send_wallet_update(user_id: str, balance: float, change: float = 0, transaction_type: str = 'update'):
    """Send wallet update via SSE event bus."""
    try:
        from .websocket_utils import broadcast_wallet_update
        broadcast_wallet_update(user_id, balance, change, transaction_type)
    except Exception as e:
        print(f"Error sending wallet update: {e}")

@shared_task(name='api.tasks.cleanup_and_reconcile_pending_orders')
def cleanup_and_reconcile_pending_orders():
    """Every 3 minutes, for unpaid PayU checkouts older than 3 minutes: ask PayU.
    Paid on PayU -> confirm the order (no lost payments). Still unpaid after
    20 minutes -> expire it and put the stock back (the row is kept, so a very
    late success is still matched and refunded to the wallet)."""
    from datetime import timedelta
    from .order_ops import expire_unpaid_order
    from .payu_verify import verify_payu_transaction
    from .views import confirm_payu_order

    now = timezone.now()
    cutoff_recent = now - timedelta(minutes=3)
    cutoff_stale = now - timedelta(minutes=20)
    cutoff_give_up = now - timedelta(days=2)

    pending_payu = Order.objects.filter(
        is_paid=False, payment_result__method='payu',
        created_at__lt=cutoff_recent, created_at__gt=cutoff_give_up,
    ).exclude(payment_result__status='expired_checked')[:500]

    for order in pending_payu:
        pay_res = order.payment_result if isinstance(order.payment_result, dict) else {}
        txnid = pay_res.get('txnid')
        try:
            if not txnid:
                if order.created_at < cutoff_stale:
                    expire_unpaid_order(order.pk, reason='no_payu_txn')
                continue
            res = verify_payu_transaction(txnid)
            if res.ok and res.payu_status == 'success':
                confirm_payu_order(order, txnid, mihpayid=res.mihpayid, raw_payload=res.raw)
                logger.info('[RECONCILE] Recovered paid PayU order %s (txnid=%s)', order.order_id, txnid)
            elif order.created_at < cutoff_stale and res.payu_status != 'success':
                # failure / pending / not found / unknown: free the stock (a late success is still
                # matched on later runs and confirmed or refunded to the wallet)
                if order.status == 'pending':
                    expire_unpaid_order(order.pk, reason='payu_not_paid')
                elif order.created_at < now - timedelta(hours=2):
                    # Expired and still unpaid after 2 hours: stop asking PayU about it.
                    Order.objects.filter(pk=order.pk).update(
                        payment_result={**pay_res, 'status': 'expired_checked'})
        except Exception as exc:
            logger.error('[RECONCILE ERROR] Order %s: %s', order.order_id, exc)

    cleanup_pending_razorpay_orders()


@shared_task(name='api.tasks.cleanup_pending_razorpay_orders')
def cleanup_pending_razorpay_orders():
    """Expire unpaid Razorpay checkouts older than 10 minutes (stock goes back)."""
    from datetime import timedelta
    from .order_ops import expire_unpaid_order
    cutoff_time = timezone.now() - timedelta(minutes=10)
    count = 0
    for pk in Order.objects.filter(is_paid=False, status='pending', payment_result__method='razorpay',
                                   created_at__lt=cutoff_time).values_list('pk', flat=True)[:500]:
        try:
            count += bool(expire_unpaid_order(pk, reason='razorpay_not_paid'))
        except Exception as exc:
            logger.error('Error expiring pending Razorpay order %s: %s', pk, exc)
    return count


# ------------------------------------------------------------------ emails (sent by the worker,
# so checkout never waits for the mail server)
@shared_task(name='api.tasks.send_order_email', autoretry_for=(Exception,), retry_backoff=30, max_retries=3)
def send_order_email(kind: str, order_id: str, reason: str = ''):
    from . import emails
    order = Order.objects.select_related('user', 'shop').filter(pk=order_id).first()
    if not order or not order.user or not order.user.email or order.user.email.endswith(('.local', '@kiosk.local')):
        return False
    if kind == 'confirmation':
        return emails.send_order_confirmation(order)
    if kind == 'ready':
        return emails.send_order_ready(order)
    if kind == 'refund':
        return emails.send_refund(order, reason)
    return False


@shared_task(name='api.tasks.send_account_email')
def send_account_email(kind: str, user_id: str):
    from . import emails
    from .models import User
    user = User.objects.filter(pk=user_id).first()
    if not user or not user.email:
        return False
    if kind == 'welcome':
        return emails.send_welcome(user.email, user.name)
    return False


def queue_order_email(kind: str, order_id, reason: str = ''):
    """Queue after the database commit; never raises."""
    from django.db import transaction as _tx

    def _go():
        try:
            send_order_email.delay(kind, str(order_id), reason)
        except Exception as exc:
            logger.warning('could not queue %s email for %s: %s', kind, order_id, exc)
    _tx.on_commit(_go)


@shared_task(name='api.tasks.deliver_network_print', soft_time_limit=30)
def deliver_network_print(job_id):
    """Send one queued print job to a LAN thermal printer and record the result."""
    import base64
    from django.utils import timezone as _tz
    from .models import PrintJob
    from .printing import PrintError, finish_job, send_to_network_printer
    updated = PrintJob.objects.filter(pk=job_id, status='queued').update(status='sending', sent_at=_tz.now())
    if not updated:
        return 'skipped'
    job = PrintJob.objects.select_related('station').get(pk=job_id)
    try:
        send_to_network_printer(job.station, base64.b64decode(job.payload))
    except PrintError as exc:
        return finish_job(job_id, False, str(exc))
    except OSError as exc:
        logger.warning('print to %s failed: %s', job.station.name, exc)
        return finish_job(job_id, False, 'Could not reach the printer.')
    return finish_job(job_id, True)
