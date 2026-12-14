import hashlib
import hmac
import time

DEFAULT_TOLERANCE_SECONDS = 600
_FIELDS = ("payment_id", "status", "amount", "currency", "method", "reference", "timestamp")


def _get(params, key):
    """One string value, or None. A repeated parameter (a list of several) is never valid."""
    if hasattr(params, "getlist"):  # Flask/Werkzeug MultiDict, Django QueryDict
        values = params.getlist(key)
    else:
        value = params.get(key)
        values = value if isinstance(value, (list, tuple)) else ([] if value is None else [value])
    if len(values) > 1:
        raise ValueError(key)
    return values[0] if values else None


def verify_return(params, secret, tolerance=DEFAULT_TOLERANCE_SECONDS):
    """Check the signed query parameters OuraPayment adds to your return_url.

    ``params`` is the query string as a mapping (``request.args``, ``request.GET``, a dict or
    ``urllib.parse.parse_qs`` output). The secret is your webhook secret. Only trust ``status``
    when this returns True, and still let the webhook mark the order paid.
    """
    if not secret:
        return False
    try:
        values = {k: _get(params, k) for k in _FIELDS + ("signature",)}
        timestamp = int(values["timestamp"] or "")
    except ValueError:
        return False
    if timestamp <= 0 or not values["signature"] or abs(int(time.time()) - timestamp) > tolerance:
        return False
    canonical = "|".join(values[k] or "" for k in _FIELDS)
    expected = hmac.new(secret.encode("utf-8"), canonical.encode("utf-8"), hashlib.sha256).hexdigest()
    return hmac.compare_digest(str(values["signature"]), expected)
