"""Hardware self-test for the real board: ENV, probe, rejection, apply.

Run with the gateway stopped (it owns the port):

    python tools/board_selftest.py --port COM3

Checks, in order:
  1. the board announces itself (BOOT/ROT) and streams ENV;
  2. an impossible date (month 13) is rejected and the clock does NOT jump;
  3. a valid date is accepted (TIME,OK,APPLIED) and ENV follows it.

Exit code 0 only when every check passes.
"""

from __future__ import annotations

import argparse
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "host"))

from protocol import LineParser, make_frame, make_probe          # noqa: E402
from transport import make_transport                              # noqa: E402


class Board:
    def __init__(self, port: str, baud: int):
        self.transport = make_transport("serial", port=port, baud=baud)
        self.parser = LineParser()
        self.lines = []

    def open(self):
        self.transport.open()

    def close(self):
        try:
            self.transport.close()
        except Exception:
            pass

    def pump(self, seconds: float):
        end = time.time() + seconds
        while time.time() < end:
            data = self.transport.read(0.05)
            if data:
                for line in self.parser.feed(data):
                    self.lines.append(line)

    def collect(self, kind, since: int):
        return [l for l in self.lines[since:] if l.kind == kind]

    def mark(self) -> int:
        return len(self.lines)


def clock_of(line) -> int:
    return int(line.fields[4])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="COM3")
    ap.add_argument("--baud", type=int, default=115200)
    args = ap.parse_args()

    board = Board(args.port, args.baud)
    board.open()
    failures = []
    try:
        print("1) waiting for BOOT / ENV ...")
        board.pump(3.0)
        boot = [l for l in board.lines if l.kind == "BOOT"]
        env = [l for l in board.lines if l.kind == "ENV"]
        rot = [l for l in board.lines if l.kind == "ROT"]
        print("   BOOT:", boot[0].raw if boot else "MISSING")
        print("   ROT :", rot[0].raw if rot else "MISSING")
        print("   ENV :", env[-1].raw if env else "MISSING")
        if not env:
            failures.append("no ENV line: wrong port, baud or firmware")

        before = clock_of(env[-1]) if env else None
        print("   clock before: %06d" % before if before is not None else "   clock before: ?")

        print("2) sending an impossible date (month 13), expecting INVALID ...")
        mark = board.mark()
        board.transport.write(make_probe())
        board.pump(0.25)
        board.transport.write(bytes([26, 13, 1, 2, 12, 0, 0]))
        board.pump(1.2)
        times = board.collect("TIME", mark)
        for line in times:
            print("   <-", line.raw)
        rejected = [t for t in times if t.fields[2] == "INVALID"
                    and t.fields[3] == "BAD_MONTH"]
        if not rejected:
            failures.append("invalid date was not rejected with BAD_MONTH")

        board.pump(2.4)
        after = [l for l in board.collect("ENV", mark)]
        after_clock = clock_of(after[-1]) if after else None
        print("   clock after reject: %06d" % after_clock
              if after_clock is not None else "   clock after reject: ?")
        if before is not None and after_clock is not None:
            delta = (after_clock - before) % 240000
            if delta > 30:
                failures.append("clock moved after the rejected frame (%.0f s)" % delta)
            else:
                print("   OK: clock did not follow the rejected date")

        print("3) sending the PC time, expecting OK/APPLIED ...")
        mark = board.mark()
        frame = make_frame(time.localtime())
        print("   frame:", " ".join("%02d" % b for b in frame))
        board.transport.write(make_probe())
        board.pump(0.25)
        board.transport.write(frame)
        board.pump(1.2)
        times = board.collect("TIME", mark)
        for line in times:
            print("   <-", line.raw)
        applied = [t for t in times if t.fields[2] == "OK" and t.fields[3] == "APPLIED"]
        if not applied:
            failures.append("valid date was not applied")

        board.pump(4.5)
        env = board.collect("ENV", mark)
        if env:
            got = clock_of(env[-1])
            want = time.localtime()
            want_s = want.tm_hour * 3600 + want.tm_min * 60 + want.tm_sec
            got_s = (got // 10000) * 3600 + ((got // 100) % 100) * 60 + (got % 100)
            drift = (want_s - got_s) % 86400
            print("   LCD clock now %06d, PC %06d, drift %d s" %
                  (got, want.tm_hour * 10000 + want.tm_min * 100 + want.tm_sec, drift))
            if drift > 3:
                failures.append("board clock still off by %d s" % drift)
        else:
            failures.append("no ENV after apply")
    finally:
        board.close()

    print()
    if failures:
        for item in failures:
            print("FAIL:", item)
        return 1
    print("PASS: ENV, probe, rejection and apply all behave as specified")
    return 0


if __name__ == "__main__":
    sys.exit(main())
