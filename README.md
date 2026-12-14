# ourapayment (Python)

Python SDK for [OuraPayment](https://ourapayment.com): take eSewa, Khalti and Fonepay payments in Nepal
with one integration. Server-side only: it holds your secret key. No dependencies.

```bash
pip install ourapayment
```

Needs Python 3.9 or later.

## Take a payment

```python
import os
from ourapayment import Oura

oura = Oura(os.environ["OURA_SECRET_KEY"])  # sk_test_... or sk_live_...

payment = oura.payments.create(
    {
        "amount": 125050,  # paisa: NPR 1,250.50
        "methods": ["esewa", "khalti", "fonepay"],
        "reference": "order_1234",
        "return_url": "https://shop.example.com/oura/return",
    },
    idempotency_key="order_1234",  # optional: makes a retry return the same payment
)

# Send the customer to the hosted payment page:
return redirect(payment["checkout_url"])
```

Checkout shows only the methods your account can take right now. Through `khalti` the customer can also
pay with connectIPS, mobile banking or a card.

Other calls:

```python
oura.payments.retrieve("pay_...")
oura.payments.list(limit=20, starting_after="pay_...")  # {"data": [...], "has_more": bool}
oura.payments.cancel("pay_...")  # only while not paid

oura.refunds.create("pay_...", 5000, reason="damaged item")
oura.refunds.list("pay_...")  # {"data": [...]}
```

## Confirm the payment with the webhook

The webhook is the reliable confirmation: it arrives even if the customer closes the browser. Verify it
against the **raw** request body.

```python
from ourapayment import webhooks, OuraError

@app.post("/oura/webhook")  # Flask
def oura_webhook():
    try:
        event = webhooks.construct_event(request.get_data(), request.headers.get("X-Oura-Signature", ""), os.environ["OURA_WEBHOOK_SECRET"])
    except OuraError:
        return "", 400
    if event["type"] == "payment.succeeded":
        ...  # mark the order event["data"]["reference"] as paid, once; check event["data"]["amount"]
    return "", 200
```

Event types: `payment.succeeded`, `payment.failed`, `payment.expired`, `payment.cancelled`, and for refunds
`refund.succeeded`, `refund.failed` and `refund.manual_required` (eSewa and Fonepay: finish it in their portal).

## Check the return URL

When the customer comes back, OuraPayment adds signed parameters to your `return_url`. Check them before
you show "paid", and find the order by `payment_id` or `reference`, never by a parameter you added yourself.

```python
from ourapayment import verify_return

@app.get("/oura/return")
def oura_return():
    if not verify_return(request.args, os.environ["OURA_WEBHOOK_SECRET"]):
        return "Invalid return", 400
    # request.args["status"] is now trustworthy for display. The webhook still marks the order paid.
```

`verify_return` takes `request.args` (Flask), `request.GET` (Django), a dict, or `urllib.parse.parse_qs` output.

## Errors

Every failed call raises `OuraError` with `code` (for example `VALIDATION_ERROR`, `UNAUTHORIZED`,
`CONFLICT`, `RATE_LIMITED`), `status`, `message` and `request_id`. Reads and calls with an Idempotency-Key are
retried twice on network errors, 429 and 5xx.

```python
Oura(key, base_url="https://api.ourapayment.com", timeout=30, max_retries=2)
```

## Development

```bash
python -m unittest discover -s tests
```

## Links

* Docs: <https://docs.ourapayment.com/sdks/python/>
* API reference: <https://docs.ourapayment.com/api/>
* Report a security issue: security@ourapayment.com

MIT licensed. Contributions are welcome.
