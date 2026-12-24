import unittest
from pager import page_count


class Hidden(unittest.TestCase):
    def test_more_sizes(self):
        self.assertEqual([page_count(t, 7) for t in (0, 1, 7, 8, 14)], [0, 1, 1, 2, 2])
