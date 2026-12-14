import hashlib
import hmac
import os
import sys
import time
import unittest
import urllib.parse

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from ourapayment import verify_return  # noqa: E402

SECRET = "whsec_test_secret"


def signed(**over):
    p = {"payment_id": "pay_1", "status": "succeeded", "amount": "12550", "currency": "NPR",
         "method": "esewa", "reference": "order_42", "timestamp": str(int(time.time()))}
    p.update(over)
    canonical = "|".join(p.get(k) or "" for k in ("payment_id", "status", "amount", "currency", "method", "reference", "timestamp"))
    p["signature"] = hmac.new(SECRET.encode(), canonical.encode(), hashlib.sha256).hexdigest()
    return p


class ReturnTests(unittest.TestCase):
    def test_accepts_fresh_untouched(self):
        self.assertTrue(verify_return(signed(), SECRET))
        self.assertTrue(verify_return(urllib.parse.parse_qs(urllib.parse.urlencode(signed())), SECRET))

    def test_missing_method_and_reference_sign_as_empty(self):
        p = signed(method="", reference="")
        del p["method"], p["reference"]
        self.assertTrue(verify_return(p, SECRET))

    def test_rejects_changes_wrong_secret_old_and_repeated(self):
        self.assertFalse(verify_return(dict(signed(), status="failed"), SECRET))
        self.assertFalse(verify_return(dict(signed(), amount="100"), SECRET))
        self.assertFalse(verify_return(signed(), "whsec_wrong"))
        self.assertFalse(verify_return(signed(timestamp=str(int(time.time()) - 3600)), SECRET))
        q = urllib.parse.parse_qs(urllib.parse.urlencode(signed()))
        q["status"] = ["succeeded", "succeeded"]
        self.assertFalse(verify_return(q, SECRET))


if __name__ == "__main__":
    unittest.main()
