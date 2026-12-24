import unittest
from cart import Cart


class CartTest(unittest.TestCase):
    def test_new_cart_is_empty(self):
        Cart().add("A1")
        self.assertEqual(Cart().items, [])
