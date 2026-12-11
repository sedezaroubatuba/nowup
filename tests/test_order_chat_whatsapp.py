"""Regression coverage for the accepted-order contact gate without starting the app."""
import ast
import re
import unittest
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
source = (ROOT / "app.py").read_text(encoding="utf-8")
functions = [node for node in ast.parse(source).body if isinstance(node, ast.FunctionDef)
             and node.name in {"normalize_phone", "order_chat_whatsapp_url"}]
namespace = {"re": re, "quote": quote}
exec(compile(ast.Module(body=functions, type_ignores=[]), "app.py", "exec"), namespace)
contact_url = namespace["order_chat_whatsapp_url"]

class OrderChatWhatsAppTest(unittest.TestCase):
    def setUp(self):
        self.order = {"status": "confirmed", "store_whatsapp": "(12) 99999-0000",
                      "customer_phone": "(12) 98888-0000", "order_code": "NU123"}

    def test_only_accepted_active_orders(self):
        for status in ("new", "reviewing", "awaiting_approval", "revision_approved", "awaiting_payment", "whatsapp_finalized",
                       "whatsapp", "rejected", "cancelled", "completed", ""):
            self.order["status"] = status
            for role in ("customer", "professional"):
                self.assertEqual(contact_url(self.order, role), "")
        for status in ("confirmed", "preparing", "ready", "out_for_delivery"):
            self.order["status"] = status
            self.assertTrue(contact_url(self.order, "customer"))
            self.assertTrue(contact_url(self.order, "professional"))

    def test_recipient_and_validation(self):
        self.assertTrue(contact_url(self.order, "customer").startswith("https://wa.me/5512999990000?text="))
        self.assertTrue(contact_url(self.order, "professional").startswith("https://wa.me/5512988880000?text="))
        self.assertEqual(contact_url(self.order, "admin"), "")
        self.order["store_whatsapp"] = ""
        self.assertEqual(contact_url(self.order, "customer"), "")

    def test_client_fails_closed(self):
        template = (ROOT / "templates/order_chat.html").read_text(encoding="utf-8")
        script = (ROOT / "static/order-chat206.js").read_text(encoding="utf-8")
        self.assertIn('data-whatsapp206 class="nu206-whatsapp"', template)
        self.assertIn('title="Conversar pelo WhatsApp" hidden', template)
        self.assertIn('data.whatsapp_available!==true', script)

if __name__ == "__main__":
    unittest.main()
