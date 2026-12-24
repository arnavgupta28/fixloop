import unittest
from pager import page_count


class PagerTest(unittest.TestCase):
    def test_exact_multiple(self):
        self.assertEqual(page_count(20, 10), 2)

    def test_partial_page(self):
        self.assertEqual(page_count(21, 10), 3)
