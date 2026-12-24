import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "run_validation", ROOT / "validation" / "run_validation.py")
run_validation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run_validation)


class ValidationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = run_validation.main(write=False)

    def test_all_checks_pass(self):
        self.assertTrue(self.r["all_checks_passed"])
        self.assertEqual(self.r["checks_passed"], self.r["checks_total"])

    def test_revenue_and_orders(self):
        self.assertEqual(self.r["completed_orders"], 15)
        self.assertEqual(self.r["gross_revenue"], 2469.22)
        self.assertEqual(self.r["units_sold"], 25)

    def test_exclusions_and_dedupe(self):
        self.assertEqual(self.r["excluded_orders_by_status"],
                         {"cancelled": 1, "pending": 1, "refunded": 1})
        self.assertEqual(self.r["duplicate_payments_deduped"], 1)

    def test_top_product_and_customer(self):
        self.assertEqual(self.r["top_product"]["product_name"], "Standing Desk")
        self.assertEqual(self.r["top_customer"]["lifetime_value"], 583.93)

    def test_incremental_and_snapshot(self):
        self.assertEqual(self.r["incremental"]["daily_rows_after"], 6)
        self.assertEqual(self.r["incremental"]["gross_revenue_after"], 2649.11)
        self.assertEqual(self.r["snapshot"]["changed_customers"], 1)
        self.assertEqual(self.r["snapshot"]["current_rows"], 8)


if __name__ == "__main__":
    unittest.main()
