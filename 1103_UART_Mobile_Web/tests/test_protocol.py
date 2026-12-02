"""Protocol tests: line framing, date framing, probe handshake.

Run with:  python -m unittest discover -s tests -v
"""

import os
import sys
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "host"))

import protocol
from protocol import (
    LineParser,
    SyncEngine,
    frame_is_sane,
    make_frame,
    make_probe,
)


class ParserTests(unittest.TestCase):
    def test_line_split_across_reads(self):
        parser = LineParser()
        self.assertEqual(parser.feed(b"ENV,1,2"), [])
        lines = parser.feed(b"65,580,120000\r\n")
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0].kind, "ENV")
        self.assertEqual(lines[0].fields, ["ENV", "1", "265", "580", "120000"])

    def test_several_lines_in_one_read(self):
        parser = LineParser()
        lines = parser.feed(b"ACK,1\r\nENV,2,250,600,120001\r\nTIME,9,OK,APPLIED\r\n")
        self.assertEqual([l.kind for l in lines], ["ACK", "ENV", "TIME"])

    def test_garbage_is_counted_not_raised(self):
        parser = LineParser()
        lines = parser.feed(b"hello world\r\n\x00\x01 junk\r\nENV,3,200,500,010203\r\n")
        self.assertEqual([l.kind for l in lines], ["ENV"])
        self.assertEqual(parser.bad_lines, 2)

    def test_overlong_without_terminator_is_dropped(self):
        parser = LineParser()
        parser.feed(b"A" * 400)
        self.assertEqual(parser.overlong, 1)
        lines = parser.feed(b"ENV,4,210,510,010204\r\n")
        self.assertEqual(len(lines), 1)

    def test_bad_numeric_field_rejected(self):
        parser = LineParser()
        lines = parser.feed(b"ENV,1,two,580,120000\r\n")
        self.assertEqual(lines, [])

    def test_rot_line_is_recognised(self):
        parser = LineParser()
        lines = parser.feed(b"ROT,3\r\n")
        self.assertEqual([l.kind for l in lines], ["ROT"])
        self.assertEqual(lines[0].fields[1], "3")


class FrameTests(unittest.TestCase):
    def test_frame_layout_and_weekday(self):
        when = time.strptime("2026-12-01 16:20:30", "%Y-%m-%d %H:%M:%S")
        frame = make_frame(when)
        self.assertEqual(len(frame), protocol.FRAME_LEN)
        self.assertEqual(list(frame), [26, 12, 1, 2, 16, 20, 30])   # Tuesday = 2

    def test_sunday_is_seven(self):
        when = time.strptime("2026-12-06 00:00:00", "%Y-%m-%d %H:%M:%S")
        self.assertEqual(make_frame(when)[3], 7)

    def test_probe_is_a_single_marker(self):
        self.assertEqual(make_probe(), b"\xff")

    def test_sane_rejects_probe_and_bad_fields(self):
        self.assertFalse(frame_is_sane(b"\xff" * 7))
        self.assertFalse(frame_is_sane(make_probe()))
        self.assertFalse(frame_is_sane(bytes([26, 13, 1, 2, 0, 0, 0])))
        self.assertFalse(frame_is_sane(bytes([26, 12, 32, 2, 0, 0, 0])))
        self.assertFalse(frame_is_sane(bytes([26, 12, 1, 0, 0, 0, 0])))
        self.assertFalse(frame_is_sane(bytes([26, 12, 1, 2, 24, 0, 0])))
        self.assertTrue(frame_is_sane(bytes([26, 12, 1, 2, 23, 59, 59])))


class SyncEngineTests(unittest.TestCase):
    def setUp(self):
        self.sent = []
        self.engine = SyncEngine(self.sent.append)
        self.frame = bytes([26, 12, 1, 2, 16, 20, 30])

    def _acks(self, start, count):
        for n in range(count):
            self.engine.on_ack((start + n) % 256)

    def _probe_ok(self, ack):
        self.engine.on_ack(ack)
        self.engine.on_time(ack, "INVALID", "PROBE", now=0.05 * ack)

    def test_happy_path(self):
        rid = self.engine.start(self.frame, now=10.0)
        self.assertEqual(self.sent, [make_probe()])
        self.assertEqual(self.engine.state, "wait_probe")

        self._probe_ok(1)
        self.assertEqual(self.sent[-1], self.frame)
        self.assertEqual(self.engine.state, "wait_frame")

        self._acks(2, 7)
        self.engine.on_time(8, "OK", "APPLIED", now=10.4)
        self.assertEqual(self.engine.state, "confirmed")
        self.assertEqual(self.engine.ack, 8)
        self.assertEqual(self.engine.snapshot()["request_id"], rid)

    def test_probe_answered_ok_is_a_failure(self):
        self.engine.start(self.frame, now=0.0)
        self.engine.on_ack(1)
        self.engine.on_time(1, "OK", "APPLIED", now=0.1)
        # One automatic retry is allowed, the real frame is still not written.
        self.assertEqual(self.engine.state, "wait_probe")
        self.assertEqual(self.sent, [make_probe(), make_probe()])
        self.engine.on_ack(2)
        self.engine.on_time(2, "OK", "APPLIED", now=0.2)
        self.assertEqual(self.engine.state, "failed")
        self.assertIn("boundary", self.engine.detail)
        self.assertEqual(self.sent, [make_probe(), make_probe()])

    def test_retry_then_aligned_probe_proceeds(self):
        # A receiver that only answers correctly on the second marker must
        # recover instead of giving up on the first answer.
        self.engine.start(self.frame, now=0.0)
        self.engine.on_ack(1)
        self.engine.on_time(1, "INVALID", "BAD_YEAR", now=0.1)
        self.assertEqual(self.engine.probe_retries, 1)
        self.assertEqual(len(self.sent), 2)

        self._probe_ok(2)
        self.assertEqual(self.sent[-1], self.frame)
        self._acks(3, 7)
        self.engine.on_time(9, "OK", "APPLIED", now=0.3)
        self.assertEqual(self.engine.state, "confirmed")

    def test_broken_ack_sequence_is_a_failure(self):
        self.engine.start(self.frame, now=0.0)
        self._probe_ok(1)
        # Seven frame bytes but one acknowledge jumped: the host must not
        # believe the TIME line that follows.
        for ack in (2, 3, 4, 9, 6, 7, 8):
            self.engine.on_ack(ack)
        self.engine.on_time(8, "OK", "APPLIED", now=0.2)
        self.assertEqual(self.engine.state, "failed")
        self.assertIn("acknowledge", self.engine.detail)

    def test_missing_probe_ack_is_a_failure(self):
        self.engine.start(self.frame, now=0.0)
        self.engine.on_time(1, "INVALID", "PROBE", now=0.1)
        self.assertEqual(self.engine.state, "failed")
        self.assertIn("probe acknowledge", self.engine.detail)
        self.assertEqual(self.sent, [make_probe()])

    def test_timeout(self):
        self.engine.timeout_s = 1.0
        self.engine.start(self.frame, now=0.0)
        self.engine.poll(0.5)
        self.assertEqual(self.engine.state, "wait_probe")
        self.engine.poll(1.5)
        self.assertEqual(self.engine.state, "failed")

    def test_board_rejection_keeps_clock(self):
        self.engine.start(self.frame, now=0.0)
        self._probe_ok(1)
        self._acks(2, 7)
        self.engine.on_time(8, "INVALID", "BAD_DAY", now=0.2)
        self.assertEqual(self.engine.state, "failed")
        self.assertIn("BAD_DAY", self.engine.detail)

    def test_refuses_insane_frame(self):
        with self.assertRaises(ValueError):
            self.engine.start(b"\xff" * 7, now=0.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
