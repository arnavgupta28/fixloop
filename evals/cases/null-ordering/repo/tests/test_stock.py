import unittest
from stock import restock_order


class StockTest(unittest.TestCase):
    def test_unknown_before_zero(self):
        rows = [{"sku": "a", "quantity": 0}, {"sku": "b", "quantity": None}, {"sku": "c", "quantity": 4}]
        self.assertEqual([r["sku"] for r in restock_order(rows)], ["b", "a", "c"])
