import unittest
from cart import Cart


class Hidden(unittest.TestCase):
    def test_caller_list_is_not_changed(self):
        saved = ["A1"]
        cart = Cart(saved)
        cart.add("B2")
        self.assertEqual((saved, cart.items), (["A1"], ["A1", "B2"]))
