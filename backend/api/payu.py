import hashlib
import uuid
import re
from django.conf import settings


def generate_txnid(order_id: str | None = None) -> str:
    """Generate unique PayU transaction ID (<= 40 chars)."""
    prefix = "FD"
    if order_id:
        # Keep alphanumeric characters
        cleaned = re.sub(r'[^a-zA-Z0-9]', '', str(order_id))[-6:]
        return f"{prefix}-{cleaned}-{uuid.uuid4().hex[:10]}"
    return f"{prefix}-{uuid.uuid4().hex[:14]}"


def _format_amount(amount) -> str:
    return f"{float(amount):.2f}"


def _sha512_hash(hash_string: str) -> str:
    return hashlib.sha512(hash_string.encode('utf-8')).hexdigest().lower()


def get_payu_salt() -> str:
    """Merchant salt used for request + response hash (PayU v1/v2)."""
    verification = getattr(settings, 'PAYU_VERIFICATION_SALT', '') or ''
    merchant = getattr(settings, 'PAYU_MERCHANT_SALT', '') or ''
    return verification or merchant


def generate_payu_hash(key, txnid, amount, productinfo, firstname, email, salt,
                       udf1='', udf2='', udf3='', udf4='', udf5=''):
    """PayU request hash: key|txnid|amount|productinfo|firstname|email|udf1..5||||||SALT"""
    hash_string = (
        f"{key}|{txnid}|{amount}|{productinfo}|{firstname}|{email}|"
        f"{udf1}|{udf2}|{udf3}|{udf4}|{udf5}||||||{salt}"
    )
    return _sha512_hash(hash_string)


def verify_payu_response_hash(params: dict) -> bool:
    """
    Verify reverse hash returned by PayU in callback / webhook:
    sha512(additionalCharges|salt|status||||||udf5|udf4|udf3|udf2|udf1|email|firstname|productinfo|amount|txnid|key)
    """
    salt = get_payu_salt()
    if not salt:
        return False

    status = params.get('status', '')
    key = params.get('key', '')
    txnid = params.get('txnid', '')
    amount = params.get('amount', '')
    productinfo = params.get('productinfo', '')
    firstname = params.get('firstname', '')
    email = params.get('email', '')
    udf5 = params.get('udf5', '')
    udf4 = params.get('udf4', '')
    udf3 = params.get('udf3', '')
    udf2 = params.get('udf2', '')
    udf1 = params.get('udf1', '')
    additional_charges = params.get('additionalCharges', '') or params.get('additional_charges', '')

    reverse_fields = (
        f"{udf5}|{udf4}|{udf3}|{udf2}|{udf1}|"
        f"{email}|{firstname}|{productinfo}|{amount}|{txnid}|{key}"
    )

    if additional_charges:
        hash_string = f"{additional_charges}|{salt}|{status}||||||{reverse_fields}"
    else:
        hash_string = f"{salt}|{status}||||||{reverse_fields}"

    calculated = _sha512_hash(hash_string)
    received = (params.get('hash') or '').lower()
    return bool(received) and calculated == received


def build_payu_params(order, user, txnid: str | None = None) -> dict:
    """Build all parameters required for PayU form POST redirect."""
    amount = float(order.total_price)
    if amount <= 0:
        raise ValueError('Cannot initiate PayU payment for zero or negative amount')

    txnid = txnid or generate_txnid(order.order_id)
    productinfo = f"Food Order - {getattr(order.shop, 'name', 'Campus Kiosk')}"[:100]
    
    # Clean user info
    name = (getattr(user, 'name', None) or 'Student').strip()
    firstname = re.sub(r'[^a-zA-Z0-9 ]', '', name)[:50] or 'Student'
    email = (getattr(user, 'email', None) or 'student@campus.edu').strip()
    phone = (getattr(user, 'phone', None) or getattr(user, 'roll_no', None) or '9999999999').strip()
    # Ensure phone is numeric and at least 10 digits
    phone = re.sub(r'[^0-9]', '', phone)
    if len(phone) < 10:
        phone = '9999999999'
    elif len(phone) > 10:
        phone = phone[-10:]

    amount_str = _format_amount(amount)
    udf1 = str(order.id)
    udf2 = str(order.order_id)

    key = getattr(settings, 'PAYU_MERCHANT_KEY', '') or ''
    salt = get_payu_salt()
    if not key or not salt:
        raise ValueError('PayU merchant key or salt is not configured')

    payu_hash = generate_payu_hash(
        key, txnid, amount_str, productinfo, firstname, email, salt,
        udf1=udf1, udf2=udf2
    )

    return {
        'key': key,
        'txnid': txnid,
        'amount': amount_str,
        'productinfo': productinfo,
        'firstname': firstname,
        'email': email,
        'phone': phone,
        'udf1': udf1,
        'udf2': udf2,
        'surl': settings.PAYU_SUCCESS_URL,
        'furl': settings.PAYU_FAILURE_URL,
        'hash': payu_hash,
        'service_provider': 'payu_paisa',
    }
