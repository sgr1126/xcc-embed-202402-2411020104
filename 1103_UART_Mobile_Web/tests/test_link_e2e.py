"""End to end: simulator -> DeviceLink -> store, including reconnect, sync,
rotation and residue recovery.

No hardware and no network: the simulator speaks the same bytes the board
would send, so this exercises the real parser, store and handshake code.
"""

import os
import sys
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "host"))

from link import DeviceLink
from simdevice import SimulatedDevice
from store import Store


def wait_for(predicate, timeout=3.0, interval=0.02):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return predicate()


class FlakyDevice(SimulatedDevice):
    """Simulator that can refuse to reopen, like an unplugged USB cable."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.fail_open = False

    def open(self):
        if self.fail_open:
            raise OSError("device not found (simulated unplug)")
        super().open()


class LinkEndToEndTests(unittest.TestCase):
    def setUp(self):
        self.device = FlakyDevice(auto_samples=False)
        self.store = Store()
        self.link = DeviceLink(self.device, self.store, auto_sync_seconds=0)
        self.link.start()
        self.assertTrue(wait_for(lambda: self.store.snapshot(time.time())
                                 ["device"]["connected"]))

    def tearDown(self):
        self.link.stop()

    def test_sample_reaches_store(self):
        self.device.emit_sample(265, 580)
        self.assertTrue(wait_for(lambda: self.store.latest_sample() is not None))
        snap = self.store.snapshot(time.time())
        self.assertEqual(snap["status"]["state"], "OK")
        self.assertEqual(snap["sample"]["t"], 26.5)
        self.assertEqual(snap["history"][-1]["h"], 58.0)

    def test_error_line_marks_status(self):
        self.device.emit_sample(265, 580)
        self.assertTrue(wait_for(lambda: self.store.latest_sample() is not None))
        self.device.emit_error("TIMEOUT")
        self.assertTrue(wait_for(lambda: self.store.snapshot(time.time())
                                 ["status"]["state"] == "ERROR"))

    def test_sync_is_confirmed_by_time_line(self):
        self.device.emit_sample(260, 570)
        self.assertTrue(wait_for(lambda: self.store.latest_sample() is not None))

        rid = self.link.request_sync()
        self.assertTrue(wait_for(lambda: self.link.sync.state in ("confirmed", "failed"),
                                 timeout=4.0))
        snap = self.link.snapshot()
        self.assertEqual(snap["request_id"], rid, "the queued id must be the one executed")
        self.assertEqual(snap["state"], "confirmed", snap.get("detail"))
        self.assertEqual(snap["detail"], "TIME confirmed by the board")

        clock = self.device._clock
        self.assertGreaterEqual(clock.tm_year, 2026)

    def test_unplug_marks_disconnected_then_recovers(self):
        self.device.emit_sample(250, 550)
        self.assertTrue(wait_for(lambda: self.store.latest_sample() is not None))

        self.device.fail_open = True
        self.device.close()
        self.assertTrue(wait_for(lambda: not self.store.snapshot(time.time())
                                 ["device"]["connected"], timeout=3.0))
        self.assertEqual(self.store.snapshot(time.time())["status"]["state"],
                         "DISCONNECTED")

        self.device.fail_open = False
        self.assertTrue(wait_for(lambda: self.store.snapshot(time.time())
                                 ["device"]["connected"], timeout=5.0))
        self.device.emit_sample(255, 560)
        self.assertTrue(wait_for(lambda: self.store.snapshot(time.time())
                                 ["status"]["state"] == "OK", timeout=3.0))

    def test_bad_ack_sequence_fails_sync_honestly(self):
        self.device.emit_sample(250, 550)
        self.assertTrue(wait_for(lambda: self.store.latest_sample() is not None))

        self.device.break_ack = True
        self.link.request_sync()
        self.assertTrue(wait_for(lambda: self.link.sync.state == "failed", timeout=4.0))
        self.assertIn("acknowledge", self.link.sync.detail)

    def test_sync_while_muted_still_succeeds(self):
        # A failing sensor must not stop the clock from being corrected.
        self.device.mute = True
        self.link.request_sync()
        self.assertTrue(wait_for(lambda: self.link.sync.state in ("confirmed", "failed"),
                                 timeout=4.0))
        self.assertEqual(self.link.sync.state, "confirmed")

    def test_rotation_command_round_trip(self):
        """The page's four direction buttons must reach the board and echo back."""
        self.link.request_rotation(2)
        self.assertTrue(wait_for(lambda: self.link.rotation == 2),
                        "no ROT line came back")
        self.assertEqual(self.device.rotation, 2)

    def test_resync_after_one_to_six_stray_bytes(self):
        """Revision requirement: 1..6 misplaced bytes must be recoverable."""
        for residue_len in range(1, 7):
            with self.subTest(residue=residue_len):
                self.device.prime(bytes([0x00, 0x01, 0x02, 0x03, 0x04, 0x05][:residue_len]))
                self.link.request_sync()
                self.assertTrue(
                    wait_for(lambda: self.link.sync.state in ("confirmed", "failed"),
                             timeout=4.0),
                    "sync stuck for residue %d" % residue_len,
                )
                self.assertEqual(self.link.sync.state, "confirmed",
                                 "residue %d: %s" % (residue_len, self.link.sync.detail))
                # A single marker already realigns the receiver, so no retry
                # should have been needed.
                self.assertEqual(self.link.sync.probe_retries, 0)


class AutoSyncTests(unittest.TestCase):
    def test_clock_is_synced_without_a_click(self):
        # The board resets to 2026-01-01, so the gateway must push the PC time
        # by itself; no user action is involved in this test.
        device = SimulatedDevice(auto_samples=False)
        store = Store()
        link = DeviceLink(device, store, auto_sync_seconds=0.5)
        link.start()
        try:
            self.assertTrue(wait_for(lambda: link.sync.state == "confirmed", timeout=8.0),
                            "auto sync never confirmed")
            self.assertGreaterEqual(link.sync.request_id, 1)
            self.assertEqual(link.snapshot()["auto_sync_s"], 0.5)
        finally:
            link.stop()

    def test_auto_sync_can_be_disabled(self):
        device = SimulatedDevice(auto_samples=False)
        store = Store()
        link = DeviceLink(device, store, auto_sync_seconds=0)
        link.start()
        try:
            self.assertTrue(wait_for(lambda: store.snapshot(time.time())
                                     ["device"]["connected"]))
            time.sleep(1.2)
            self.assertEqual(link.sync.request_id, 0)
            self.assertEqual(link.sync.state, "idle")
        finally:
            link.stop()


if __name__ == "__main__":
    unittest.main(verbosity=2)
