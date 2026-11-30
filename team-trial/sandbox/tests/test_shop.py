import unittest

from shop import notify
from shop.orders import place_order
from shop.pricing import format_price, price_with_tax
from shop.users import display_name


class ShopTest(unittest.TestCase):
    def test_tax(self):
        self.assertEqual(price_with_tax(1000), 1200)

    def test_format(self):
        self.assertEqual(format_price(1234), "€12.34")

    def test_order_sends_email(self):
        notify.SENT.clear()
        out = place_order({"id": 1, "email": "a@b.c"}, [{"price": 500, "qty": 2}])
        self.assertEqual(out["total"], 1200)
        self.assertEqual(len(notify.SENT), 1)

    def test_display_name(self):
        self.assertEqual(display_name({"email": "ana@x.io"}), "ana")


if __name__ == "__main__":
    unittest.main()
