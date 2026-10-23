import hashlib
import hmac
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from oura import webhooks  # noqa: E402
from oura.errors import OuraError  # noqa: E402

SECRET = "whsec_test_secret_key_123456789"


def sign(payload, ts, secret=SECRET):
    v1 = hmac.new(secret.encode(), f"{ts}.{payload}".encode(), hashlib.sha256).hexdigest()
    return f"t={ts},v1={v1}"


class WebhookTests(unittest.TestCase):
    def test_accepts_valid_fresh(self):
        payload = '{"id":"evt_1","type":"payment.succeeded"}'
        ts = int(time.time())
        self.assertTrue(webhooks.verify(payload, sign(payload, ts), SECRET))

    def test_rejects_tampered(self):
        payload = '{"id":"evt_1"}'
        ts = int(time.time())
        header = sign(payload, ts)
        self.assertFalse(webhooks.verify(payload + " ", header, SECRET))

    def test_rejects_wrong_secret(self):
        payload = "{}"
        ts = int(time.time())
        self.assertFalse(webhooks.verify(payload, sign(payload, ts), "wrong"))

    def test_rejects_expired(self):
        payload = "{}"
        ts = int(time.time()) - 600
        self.assertFalse(webhooks.verify(payload, sign(payload, ts), SECRET))

    def test_rejects_malformed(self):
        self.assertFalse(webhooks.verify("{}", "garbage", SECRET))
        self.assertFalse(webhooks.verify("{}", "", SECRET))

    def test_accepts_bytes_payload(self):
        payload = '{"id":"evt_2"}'
        ts = int(time.time())
        self.assertTrue(webhooks.verify(payload.encode(), sign(payload, ts), SECRET))

    def test_construct_event_ok(self):
        payload = '{"id":"evt_9","type":"payment.failed"}'
        ts = int(time.time())
        event = webhooks.construct_event(payload, sign(payload, ts), SECRET)
        self.assertEqual(event["id"], "evt_9")

    def test_construct_event_raises(self):
        with self.assertRaises(OuraError):
            webhooks.construct_event("{}", "t=1,v1=deadbeef", SECRET)


if __name__ == "__main__":
    unittest.main()
