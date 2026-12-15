"""
Per-account limits for login / OTP / password-reset.

The college network puts many students behind ONE public IP, so per-IP limits
must stay high. These limits follow the account (email or userId) instead, which
stops password/OTP guessing without blocking a whole campus.
"""
import hashlib

from rest_framework.throttling import SimpleRateThrottle


class AccountRateThrottle(SimpleRateThrottle):
    scope = 'account'

    def get_cache_key(self, request, view):
        data = getattr(request, 'data', {}) or {}
        ident = ''
        for key in ('email', 'userId', 'user_id', 'roll_no'):
            val = data.get(key) if hasattr(data, 'get') else None
            if val:
                ident = str(val).strip().lower()
                break
        if not ident:
            return None  # nothing to key on; the per-IP limit still applies
        digest = hashlib.sha256(ident.encode()).hexdigest()[:32]
        return self.cache_format % {'scope': self.scope, 'ident': f'{view.__class__.__name__}:{digest}'}


class AuthIPRateThrottle(SimpleRateThrottle):
    """Generous per-IP cap for auth endpoints (campus NAT safe)."""
    scope = 'auth_ip'

    def get_cache_key(self, request, view):
        return self.cache_format % {'scope': self.scope, 'ident': self.get_ident(request)}
