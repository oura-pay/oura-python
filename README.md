# oura (Python)

Official Oura payment gateway SDK for Python. **Zero runtime dependencies**
(stdlib only) to keep the supply-chain surface minimal. Server-side — holds your
secret key.

```bash
pip install oura
```

## Accept a payment

```python
from oura import Oura

oura = Oura("sk_live_...")  # or base_url="http://localhost:8080" in dev

payment = oura.payments.create({
    "amount": 1000,                       # paisa -> NPR 10.00
    "methods": ["esewa", "khalti", "ime"],
    "return_url": "https://shop.example.com/return",
})

redirect_to(payment["checkout_url"])      # Oura's hosted checkout
```

An `Idempotency-Key` is generated automatically; pass your own for cross-restart
safety:

```python
oura.payments.create(params, idempotency_key=f"order_{order_id}")
```

Other calls:

```python
oura.payments.retrieve("pay_123")
oura.payments.list(limit=20, starting_after="pay_123")
oura.payments.cancel("pay_123")
oura.balance()  # {"available", "pending", "currency"}
```

## Verify webhooks (Flask)

```python
from oura import webhooks
from oura.errors import OuraError

@app.post("/webhooks/oura")
def oura_webhook():
    try:
        event = webhooks.construct_event(
            request.get_data(),                       # RAW body
            request.headers.get("X-Oura-Signature"),
            os.environ["OURA_WEBHOOK_SECRET"],
        )
    except OuraError:
        return "", 400
    if event["type"] == "payment.succeeded":
        ...  # event["data"]["payment_id"]
    return "", 200
```

`webhooks.verify(raw, header, secret, tolerance=300)` returns a bool. Both use
`hmac.compare_digest` and reject stale timestamps.

## Errors

```python
from oura.errors import OuraError

try:
    oura.payments.create({"amount": -1, "methods": ["esewa"]})
except OuraError as e:
    print(e.code, e.status, e.message)  # 'VALIDATION_ERROR', 400, '...'
```

## Test

```bash
python -m unittest discover -s tests
```
