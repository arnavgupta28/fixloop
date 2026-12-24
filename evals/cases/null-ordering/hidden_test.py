import unittest
from stock import restock_order


class Hidden(unittest.TestCase):
    def test_unknown_before_negative(self):
        rows = [{"sku": "a", "quantity": -5}, {"sku": "b", "quantity": None}, {"sku": "c", "quantity": -9}]
        self.assertEqual([r["sku"] for r in restock_order(rows)], ["b", "c", "a"])
