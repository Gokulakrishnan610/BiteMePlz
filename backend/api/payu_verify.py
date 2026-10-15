import logging
from dataclasses import dataclass, field
import requests
from django.conf import settings

from .payu import _format_amount, _sha512_hash, get_payu_salt

logger = logging.getLogger('api.payu')

SUCCESS_STATUSES = {'success', 'captured'}
FAILURE_STATUSES = {
    'failure', 'failed', 'bounced', 'dropped', 'usercancelled',
    'cancelled', 'autorefund',
}
NOT_FOUND_STATUSES = {'not found', 'notfound'}
PENDING_STATUSES = {'pending', 'in progress', 'in_progress', 'initiated'}


@dataclass
class PayUVerifyResult:
    ok: bool
    payu_status: str = 'unknown'
    mihpayid: str = ''
    amount: str = ''
    raw: dict = field(default_factory=dict)
    error: str = ''


def get_payu_postservice_url() -> str:
    env = (getattr(settings, 'PAYU_ENV', 'PROD') or 'PROD').upper()
    if env in {'PRODUCTION', 'PROD', 'LIVE'}:
        return 'https://info.payu.in/merchant/postservice?form=2'
    return 'https://test.payu.in/merchant/postservice?form=2'


def _normalize_payu_status(raw_status: str) -> str:
    status = (raw_status or '').strip().lower()
    if status in SUCCESS_STATUSES:
        return 'success'
    if status in NOT_FOUND_STATUSES:
        return 'pending'
    if status in FAILURE_STATUSES:
        return 'failure'
    if status in PENDING_STATUSES:
        return 'pending'
    return 'unknown'


def verify_payu_transaction(txnid: str) -> PayUVerifyResult:
    """
    Query PayU for authoritative payment status (verify_payment API).
    Used as the ultimate guarantee against missed browser callbacks or dropped network.
    """
    key = getattr(settings, 'PAYU_MERCHANT_KEY', '') or ''
    salt = get_payu_salt()
    if not key or not salt:
        return PayUVerifyResult(ok=False, error='PayU credentials not configured')

    command = 'verify_payment'
    var1 = txnid
    payu_hash = _sha512_hash(f'{key}|{command}|{var1}|{salt}')

    try:
        response = requests.post(
            get_payu_postservice_url(),
            data={
                'key': key,
                'command': command,
                'var1': var1,
                'hash': payu_hash,
            },
            timeout=20,
        )
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException as exc:
        logger.warning('PayU verify_payment request failed for %s: %s', txnid, exc)
        return PayUVerifyResult(ok=False, error=str(exc))
    except ValueError as exc:
        logger.warning('PayU verify_payment invalid JSON for %s: %s', txnid, exc)
        return PayUVerifyResult(ok=False, error='Invalid PayU response')

    if payload.get('status') not in (1, '1'):
        return PayUVerifyResult(
            ok=False,
            raw=payload,
            error=payload.get('msg') or 'PayU verify call failed',
        )

    details = (payload.get('transaction_details') or {}).get(txnid) or {}
    raw_status = details.get('status') or ''
    normalized = _normalize_payu_status(raw_status)
    mihpayid = details.get('mihpayid') or ''
    if isinstance(mihpayid, str) and mihpayid.lower() == 'not found':
        mihpayid = ''

    amount = details.get('amt') or details.get('transaction_amount') or details.get('amount') or ''

    return PayUVerifyResult(
        ok=True,
        payu_status=normalized,
        mihpayid=mihpayid,
        amount=str(amount) if amount else '',
        raw=payload,
    )
