import hashlib
import hmac
import json
import time

from .errors import OuraError

DEFAULT_TOLERANCE_SECONDS = 300


def _parse_signature_header(header):
    """``t=<unix>,v1=<hex>[,v1=<hex>...]``: one v1 per secret while a secret is being rotated."""
    timestamp, signatures = "", []
    for segment in header.split(","):
        if "=" in segment:
            key, value = segment.split("=", 1)
            key, value = key.strip(), value.strip()
            if key == "t":
                timestamp = value
            elif key == "v1" and value:
                signatures.append(value)
    return timestamp, signatures


def _expected_signature(payload, secret, timestamp):
    message = f"{timestamp}.{payload}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()


def verify(payload, signature_header, secret, tolerance=DEFAULT_TOLERANCE_SECONDS):
    """Return True only if the signature is valid AND fresh.

    Uses a constant-time comparison and rejects timestamps outside the tolerance
    window (replay protection). Fails closed. `payload` must be the exact raw
    request body (str or bytes) — never parse-and-reserialize before calling.
    """
    if not payload or not signature_header or not secret:
        return False
    if isinstance(payload, bytes):
        payload = payload.decode("utf-8")

    raw_timestamp, signatures = _parse_signature_header(signature_header)
    try:
        timestamp = int(raw_timestamp)
    except ValueError:
        return False
    if not timestamp or not signatures:
        return False

    if abs(int(time.time()) - timestamp) > tolerance:
        return False

    expected = _expected_signature(payload, secret, timestamp)
    return any(hmac.compare_digest(sig, expected) for sig in signatures)


def construct_event(payload, signature_header, secret, tolerance=DEFAULT_TOLERANCE_SECONDS):
    """Verify and parse a webhook. Raises OuraError on failure."""
    if not verify(payload, signature_header, secret, tolerance):
        raise OuraError("INVALID_SIGNATURE", "Webhook signature verification failed", 400)
    if isinstance(payload, bytes):
        payload = payload.decode("utf-8")
    return json.loads(payload)
