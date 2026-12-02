"""Cache and status tests: 180 points, the 7 s stale rule, error handling."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "host"))

from store import Store


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.store = Store()
        self.store.set_link(True, "COM7")

    def test_ok_state_and_conversion(self):
        self.store.record_sample(seq=1, t10=265, h10=580, clock=162030, now=100.0)
        snap = self.store.snapshot(100.5)
        self.assertEqual(snap["status"]["state"], "OK")
        self.assertEqual(snap["sample"]["t"], 26.5)
        self.assertEqual(snap["sample"]["h"], 58.0)
        self.assertEqual(snap["sample"]["device_clock"], "16:20:30")
        self.assertEqual(snap["status"]["age_s"], 0.5)

    def test_history_is_capped_at_180(self):
        for i in range(200):
            self.store.record_sample(seq=i, t10=200 + i, h10=500, clock=120000, now=float(i))
        snap = self.store.snapshot(200.0)
        self.assertEqual(len(snap["history"]), 180)
        self.assertEqual(snap["history_max"], 180)
        self.assertEqual(snap["sample"]["seq"], 199)

    def test_stale_after_seven_seconds(self):
        self.store.record_sample(seq=1, t10=250, h10=600, clock=120000, now=1000.0)
        self.assertEqual(self.store.snapshot(1006.9)["status"]["state"], "OK")
        self.assertEqual(self.store.snapshot(1007.1)["status"]["state"], "STALE")

    def test_error_keeps_last_values_and_flags(self):
        self.store.record_sample(seq=1, t10=250, h10=600, clock=120000, now=100.0)
        self.store.record_error(seq=1, code="TIMEOUT", now=101.0)
        snap = self.store.snapshot(101.5)
        self.assertEqual(snap["status"]["state"], "ERROR")
        self.assertEqual(snap["sample"]["t"], 25.0)      # old value kept
        self.assertEqual(snap["status"]["error"]["code"], "TIMEOUT")

    def test_error_then_stale_prefers_stale(self):
        self.store.record_sample(seq=1, t10=250, h10=600, clock=120000, now=100.0)
        self.store.record_error(seq=1, code="CHECKSUM", now=101.0)
        self.assertEqual(self.store.snapshot(108.0)["status"]["state"], "STALE")

    def test_disconnect_never_reports_ok(self):
        self.store.record_sample(seq=1, t10=250, h10=600, clock=120000, now=100.0)
        self.store.set_link(False, "COM7", "device unplugged")
        snap = self.store.snapshot(100.2)
        self.assertEqual(snap["status"]["state"], "DISCONNECTED")
        self.assertFalse(snap["device"]["connected"])
        self.assertEqual(snap["device"]["error"], "device unplugged")

    def test_no_data_state(self):
        self.store.set_link(True, "COM7")
        self.assertEqual(self.store.snapshot(1.0)["status"]["state"], "NO_DATA")

    def test_history_keeps_only_valid_samples(self):
        self.store.record_sample(seq=1, t10=250, h10=600, clock=120000, now=1.0)
        self.store.record_error(seq=2, code="PULSE", now=2.0)
        self.assertEqual(len(self.store.history_points()), 1)

    def test_clear_wipes_memory(self):
        self.store.record_sample(seq=1, t10=250, h10=600, clock=120000, now=1.0)
        self.store.clear()
        self.assertEqual(self.store.history_points(), [])
        self.assertIsNone(self.store.latest_sample())


if __name__ == "__main__":
    unittest.main(verbosity=2)
