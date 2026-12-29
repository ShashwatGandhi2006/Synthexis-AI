import unittest
from ledger import total_with_tax, subtotal
from invoice import invoice

class LedgerTests(unittest.TestCase):
    def test_tax(self):
        self.assertAlmostEqual(total_with_tax(100), 110)
    def test_subtotal(self):
        self.assertEqual(subtotal([10, 20]), 30)
    def test_invoice(self):
        self.assertAlmostEqual(invoice([20, 30]), 55)
