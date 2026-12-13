import json
import os
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from ourapayment import Oura, OuraError  # noqa: E402

SEEN = []
RESPOND = {"fn": None}


class Handler(BaseHTTPRequestHandler):
    def _handle(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length).decode() if length else ""
        SEEN.append({"method": self.command, "path": self.path, "headers": dict(self.headers), "body": body})
        status, payload, extra = RESPOND["fn"](SEEN[-1])
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        for k, v in extra.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(json.dumps(payload).encode())

    do_GET = do_POST = _handle

    def log_message(self, *args):
        pass


class ClientTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def setUp(self):
        SEEN.clear()
        self.oura = Oura("sk_test_abc", base_url=self.base, max_retries=2)

    def test_create_sends_key_idempotency_and_body(self):
        RESPOND["fn"] = lambda r: (201, {"id": "pay_1"}, {})
        p = self.oura.payments.create({"amount": 5000, "methods": ["esewa"]}, idempotency_key="order-1")
        self.assertEqual(p["id"], "pay_1")
        req = SEEN[0]
        self.assertEqual((req["method"], req["path"]), ("POST", "/v1/payments"))
        self.assertEqual(req["headers"]["Authorization"], "Bearer sk_test_abc")
        self.assertEqual(req["headers"]["Idempotency-Key"], "order-1")
        self.assertTrue(req["headers"]["User-Agent"].startswith("ourapayment-python/"))
        self.assertEqual(json.loads(req["body"]), {"amount": 5000, "methods": ["esewa"]})

    def test_errors_carry_code_status_request_id(self):
        RESPOND["fn"] = lambda r: (400, {"error": {"code": "VALIDATION_ERROR", "message": "bad"}}, {"x-request-id": "req_9"})
        with self.assertRaises(OuraError) as ctx:
            self.oura.payments.retrieve("pay_x")
        self.assertEqual((ctx.exception.code, ctx.exception.status, ctx.exception.request_id), ("VALIDATION_ERROR", 400, "req_9"))

    def test_get_is_retried_cancel_is_not(self):
        calls = {"n": 0}

        def flaky(r):
            calls["n"] += 1
            return (503, {}, {}) if calls["n"] == 1 else (200, {"data": [], "has_more": False}, {})
        RESPOND["fn"] = flaky
        import ourapayment.client as c
        c._backoff = lambda attempt: 0
        self.assertEqual(self.oura.payments.list(limit=5), {"data": [], "has_more": False})
        self.assertEqual(len(SEEN), 2)
        self.assertEqual(SEEN[1]["path"], "/v1/payments?limit=5")
        SEEN.clear()
        RESPOND["fn"] = lambda r: (503, {}, {})
        with self.assertRaises(OuraError):
            self.oura.payments.cancel("pay_1")
        self.assertEqual(len(SEEN), 1)

    def test_refunds(self):
        RESPOND["fn"] = lambda r: (201, {"id": "rf_1"}, {}) if r["method"] == "POST" else (200, {"data": []}, {})
        self.assertEqual(self.oura.refunds.create("pay_1", 1000, reason="damaged")["id"], "rf_1")
        self.assertEqual(SEEN[0]["path"], "/v1/payments/pay_1/refunds")
        self.assertGreaterEqual(len(SEEN[0]["headers"]["Idempotency-Key"]), 8)
        self.assertEqual(json.loads(SEEN[0]["body"]), {"amount": 1000, "reason": "damaged"})
        self.assertEqual(self.oura.refunds.list("pay_1"), {"data": []})

    def test_default_base_and_https_rule(self):
        self.assertEqual(Oura("sk_test_abc")._base_url, "https://api.ourapayment.com")
        with self.assertRaises(OuraError):
            Oura("sk_test_abc", base_url="http://api.example.com")


if __name__ == "__main__":
    unittest.main()
