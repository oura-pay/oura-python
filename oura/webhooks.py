import hashlib
import hmac
import json
import time

from .errors import OuraError

DEFAULT_TOLERANCE_SECONDS = 300


def _parse_signature_header(header):
    parts = {}
    for segment in header.split(","):
        if "=" in segment:
            key, value = segment.split("=", 1)
            parts[key.strip()] = value.strip()
    return parts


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

    parts = _parse_signature_header(signature_header)
    presented = parts.get("v1", "")
    try:
        timestamp = int(parts.get("t", ""))
    except ValueError:
        return False
    if not timestamp or not presented:
        return False

    if abs(int(time.time()) - timestamp) > tolerance:
        return False

    expected = _expected_signature(payload, secret, timestamp)
    return hmac.compare_digest(presented, expected)


def construct_event(payload, signature_header, secret, tolerance=DEFAULT_TOLERANCE_SECONDS):
    """Verify and parse a webhook. Raises OuraError on failure."""
    if not verify(payload, signature_header, secret, tolerance):
        raise OuraError("INVALID_SIGNATURE", "Webhook signature verification failed", 400)
    if isinstance(payload, bytes):
        payload = payload.decode("utf-8")
    return json.loads(payload)
