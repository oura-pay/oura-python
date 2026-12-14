import json
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

from .errors import OuraError

DEFAULT_BASE_URL = "https://api.ourapayment.com"
_VERSION = "0.1.0"


class _Payments:
    def __init__(self, client):
        self._client = client

    def create(self, params, idempotency_key=None):
        """Create a payment, then send the customer to its ``checkout_url``.

        ``params``: ``amount`` (paisa), ``methods`` (``esewa``, ``khalti``, ``fonepay``) and optional
        ``currency``, ``reference``, ``description``, ``metadata``, ``return_url``, ``expires_in``.
        A random Idempotency-Key is generated if you don't pass one (e.g. your order ID).
        """
        return self._client._request(
            "POST",
            "/v1/payments",
            body=params,
            idempotency_key=idempotency_key or str(uuid.uuid4()),
        )

    def retrieve(self, payment_id):
        return self._client._request("GET", f"/v1/payments/{urllib.parse.quote(payment_id)}")

    def list(self, limit=None, starting_after=None):
        """One page: ``{"data": [...], "has_more": bool}``. Pass the last ID as ``starting_after``."""
        query = {}
        if limit is not None:
            query["limit"] = limit
        if starting_after is not None:
            query["starting_after"] = starting_after
        return self._client._request("GET", "/v1/payments", query=query)

    def cancel(self, payment_id):
        """Cancel a payment that is not paid yet (status ``created`` or ``pending``)."""
        return self._client._request(
            "POST", f"/v1/payments/{urllib.parse.quote(payment_id)}/cancel"
        )


class _Refunds:
    def __init__(self, client):
        self._client = client

    def create(self, payment_id, amount, reason=None, idempotency_key=None):
        """Refund part or all of a succeeded payment (amount in paisa)."""
        body = {"amount": amount}
        if reason is not None:
            body["reason"] = reason
        return self._client._request(
            "POST",
            f"/v1/payments/{urllib.parse.quote(payment_id)}/refunds",
            body=body,
            idempotency_key=idempotency_key or str(uuid.uuid4()),
        )

    def list(self, payment_id):
        return self._client._request("GET", f"/v1/payments/{urllib.parse.quote(payment_id)}/refunds")


class Oura:
    """Server-side client. Holds your secret key: never use it in a browser."""

    def __init__(self, api_key, base_url=None, timeout=30, max_retries=2):
        if not api_key or not isinstance(api_key, str):
            raise OuraError("VALIDATION_ERROR", "An API key (sk_test_... or sk_live_...) is required", 0)
        self._api_key = api_key
        base = (base_url or DEFAULT_BASE_URL).rstrip("/")
        if not base.startswith("https://") and not base.startswith(
            ("http://localhost", "http://127.0.0.1")
        ):
            raise OuraError("VALIDATION_ERROR", "base_url must use https (localhost may use http)", 0)
        self._base_url = base
        self._timeout = timeout
        self._max_retries = max_retries
        self.payments = _Payments(self)
        self.refunds = _Refunds(self)

    def _request(self, method, path, query=None, body=None, idempotency_key=None):
        url = self._base_url + path
        if query:
            url += "?" + urllib.parse.urlencode(query)

        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Accept": "application/json",
            "User-Agent": f"ourapayment-python/{_VERSION}",
        }
        if data is not None:
            headers["Content-Type"] = "application/json"
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key

        # Retrying is safe only when the server can tell a retry from a new request.
        retryable = method == "GET" or bool(idempotency_key)
        last_err = None
        for attempt in range(self._max_retries + 1):
            request = urllib.request.Request(url, data=data, headers=headers, method=method)
            try:
                with urllib.request.urlopen(request, timeout=self._timeout) as resp:
                    text = resp.read().decode("utf-8")
                    return json.loads(text) if text else None
            except urllib.error.HTTPError as e:
                text = e.read().decode("utf-8", errors="replace")
                err = _to_oura_error(e.code, text, e.headers.get("x-request-id"))
                if retryable and (e.code == 429 or e.code >= 500):
                    if attempt < self._max_retries:
                        last_err = err
                        time.sleep(_backoff(attempt))
                        continue
                raise err
            except urllib.error.URLError as e:
                last_err = OuraError("CONNECTION_ERROR", str(e.reason), 0)
                if retryable and attempt < self._max_retries:
                    time.sleep(_backoff(attempt))
                    continue
                raise last_err
        raise last_err or OuraError("CONNECTION_ERROR", "Request failed", 0)


def _to_oura_error(status, text, request_id=None):
    try:
        err = (json.loads(text) or {}).get("error", {})
    except (ValueError, AttributeError):
        err = {}
    return OuraError(
        err.get("code", "INTERNAL"),
        err.get("message", f"HTTP {status}"),
        status,
        err.get("details"),
        request_id,
    )


def _backoff(attempt):
    return min(1.0 * (2 ** attempt), 4.0)
