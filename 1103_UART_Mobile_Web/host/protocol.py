"""Line protocol shared by the board and the PC gateway.

Uplink lines (board -> PC), ASCII, CRLF terminated:

    BOOT,<proto>,<mcu>
    ENV,<seq>,<t10>,<h10>,<hhmmss>
    ERR,<seq>,<code>
    ACK,<n>
    TIME,<n>,<OK|INVALID>,<reason>

Downlink (PC -> board) is binary: seven bytes
    year month day week hour minute second
preceded by a single 0xFF marker that makes the receiver discard any
partially assembled frame, then the real date.  See docs/protocol.md for why
0xFF and not 0x00.

This module is deliberately dependency free: it is the part the unit tests
exercise hardest, so it must not need a serial port or a network stack.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import List, Optional

PROTO_VERSION = 2
FRAME_LEN = 7
PROBE_BYTE = 0xFF

STALE_AFTER_S = 7.0
HISTORY_MAX = 180


@dataclass
class Line:
    """One decoded uplink line."""

    kind: str                 # BOOT | ENV | ERR | ACK | TIME | UNKNOWN
    fields: List[str]
    raw: str
    ts: float = field(default_factory=time.time)

    @property
    def is_valid(self) -> bool:
        return self.kind != "UNKNOWN"


class LineParser:
    """Byte stream to lines.

    A serial read can split a line anywhere, and a hostile/garbled stream can
    contain whatever bytes.  The parser therefore only commits a line when it
    has a terminator, drops oversized garbage and never raises.
    """

    MAX_LINE = 256

    def __init__(self) -> None:
        self._buf = bytearray()
        self.bad_lines = 0
        self.overlong = 0

    def feed(self, data: bytes) -> List[Line]:
        out: List[Line] = []
        self._buf.extend(data)
        while True:
            idx = self._buf.find(b"\n")
            if idx < 0:
                if len(self._buf) > self.MAX_LINE:
                    # No terminator in 256 bytes: the sender is not speaking
                    # this protocol, resynchronise on the next readable line.
                    cut = self._buf.rfind(b"\r")
                    if cut < 0:
                        self.overlong += 1
                        self._buf.clear()
                    else:
                        del self._buf[: cut + 1]
                break
            raw = bytes(self._buf[:idx])
            del self._buf[: idx + 1]
            text = raw.rstrip(b"\r").decode("ascii", errors="replace")
            line = parse_line(text)
            if line.is_valid:
                out.append(line)
            else:
                self.bad_lines += 1
        return out


def parse_line(text: str) -> Line:
    text = text.strip()
    if not text:
        return Line("UNKNOWN", [], text)
    fields = text.split(",")
    kind = fields[0]

    if kind == "ENV" and len(fields) == 5:
        try:
            int(fields[1]); int(fields[2]); int(fields[3]); int(fields[4])
        except ValueError:
            return Line("UNKNOWN", fields, text)
        return Line("ENV", fields, text)

    if kind == "ERR" and len(fields) == 3:
        try:
            int(fields[1])
        except ValueError:
            return Line("UNKNOWN", fields, text)
        return Line("ERR", fields, text)

    if kind == "ACK" and len(fields) == 2:
        try:
            int(fields[1])
        except ValueError:
            return Line("UNKNOWN", fields, text)
        return Line("ACK", fields, text)

    if kind == "TIME" and len(fields) == 4:
        try:
            int(fields[1])
        except ValueError:
            return Line("UNKNOWN", fields, text)
        return Line("TIME", fields, text)

    if kind == "ROT" and len(fields) == 2:
        try:
            int(fields[1])
        except ValueError:
            return Line("UNKNOWN", fields, text)
        return Line("ROT", fields, text)

    if kind == "BOOT" and len(fields) == 3:
        return Line("BOOT", fields, text)

    return Line("UNKNOWN", fields, text)


def make_probe() -> bytes:
    """One 0xFF byte: an out-of-band marker that resets the frame boundary.

    It is deliberately not a filler pattern.  Seven filler bytes would leave
    the same r mod 7 residue behind and could never realign a receiver that
    already held r stray bytes; a marker that the receiver consumes by
    discarding its partial frame always realigns, whatever r was.
    """
    return bytes([PROBE_BYTE])


def make_frame(when: time.struct_time) -> bytes:
    """Seven byte date/time frame; weekday is Monday=1 .. Sunday=7."""
    return bytes(
        [
            when.tm_year % 100,
            when.tm_mon,
            when.tm_mday,
            when.tm_wday + 1,
            when.tm_hour,
            when.tm_min,
            when.tm_sec,
        ]
    )


def frame_is_sane(frame: bytes) -> bool:
    """Host side mirror of Proto_Validate, used before writing to the port."""
    if len(frame) != FRAME_LEN:
        return False
    year, month, day, week, hour, minute, second = frame
    if frame == bytes([PROBE_BYTE]) * FRAME_LEN:
        return False
    if year > 99 or not 1 <= month <= 12 or not 1 <= day <= 31:
        return False
    if not 1 <= week <= 7:
        return False
    if hour > 23 or minute > 59 or second > 59:
        return False
    return True


class SyncEngine:
    """Probe + frame handshake, driven by ACK and TIME lines.

    The engine never sleeps and never touches a port: the caller passes the
    current monotonic time and a `send` callback.  That makes the whole
    handshake testable without hardware, and keeps the "HTTP 202 is not
    success" rule in one place.
    """

    IDLE = "idle"
    WAIT_PROBE = "wait_probe"
    WAIT_FRAME = "wait_frame"
    CONFIRMED = "confirmed"
    FAILED = "failed"

    def __init__(self, send, clock=None) -> None:
        self._send = send
        self._clock = clock or time.time
        self.state = self.IDLE
        self.request_id = 0
        self.detail = "no request"
        self.ack = None
        self.stage_acks: List[int] = []
        self.started_at = None
        self.finished_at = None
        self.timeout_s = 1.5
        self.max_probe_retries = 1
        self.probe_retries = 0
        self._deadline = 0.0
        self._frame = b""

    # -- request -----------------------------------------------------------

    def start(self, frame: bytes, now: float, request_id: Optional[int] = None) -> int:
        if not frame_is_sane(frame):
            raise ValueError("refusing to send an invalid date frame")
        if request_id is None:
            self.request_id += 1
        else:
            self.request_id = request_id
        self._frame = frame
        self.stage_acks = []
        self.probe_retries = 0
        self.state = self.WAIT_PROBE
        self.detail = "probe sent, waiting for INVALID/PROBE"
        self.started_at = now
        self.finished_at = None
        self.ack = None
        self._deadline = now + self.timeout_s
        self._send(make_probe())
        return self.request_id

    def fail(self, detail: str, now: float) -> None:
        if self.state in (self.CONFIRMED, self.FAILED):
            return
        self.state = self.FAILED
        self.detail = detail
        self.finished_at = now

    # -- events ------------------------------------------------------------

    def on_ack(self, ack: int) -> None:
        if self.state in (self.WAIT_PROBE, self.WAIT_FRAME):
            self.stage_acks.append(ack)

    def on_time(self, ack: int, result: str, reason: str, now: float) -> None:
        if self.state == self.WAIT_PROBE:
            # The probe is one byte, so exactly one acknowledge is expected.
            if self._acks_are_consecutive(expected=1) is False:
                self.fail("probe acknowledge sequence broken", now)
                return
            if result == "INVALID" and reason == "PROBE":
                self.ack = ack
                self.stage_acks = []
                self._send(self._frame)
                self.state = self.WAIT_FRAME
                self.detail = "frame sent, waiting for OK/APPLIED"
                self._deadline = now + self.timeout_s
                return

            # A receiver that answers the marker with anything else is not
            # running the expected firmware.  One retry distinguishes a lost
            # line from a wrong protocol; the frame is never sent blindly.
            if self.probe_retries < self.max_probe_retries:
                self.probe_retries += 1
                self.stage_acks = []
                self._send(make_probe())
                self.detail = ("probe answered %s/%s, retried %d"
                               % (result, reason, self.probe_retries))
                self._deadline = now + self.timeout_s
                return

            self.fail("probe answered %s/%s, boundary not recovered" % (result, reason), now)
            return

        if self.state == self.WAIT_FRAME:
            if self._acks_are_consecutive(expected=FRAME_LEN) is False:
                self.fail("frame acknowledge sequence broken", now)
                return
            if result == "OK" and reason == "APPLIED":
                self.state = self.CONFIRMED
                self.ack = ack
                self.detail = "TIME confirmed by the board"
                self.finished_at = now
            else:
                self.state = self.FAILED
                self.ack = ack
                self.detail = "board rejected the frame: %s/%s" % (result, reason)
                self.finished_at = now

    def poll(self, now: float) -> None:
        if self.state in (self.WAIT_PROBE, self.WAIT_FRAME) and now > self._deadline:
            self.fail("timeout in state %s" % self.state, now)

    def _acks_are_consecutive(self, expected: int = None) -> bool:
        acks = self.stage_acks
        if not acks:
            return False
        if expected is not None:
            if len(acks) < expected:
                return False
            acks = acks[-expected:]
        for a, b in zip(acks, acks[1:]):
            if (b - a) % 256 != 1:
                return False
        return True

    # -- reporting ---------------------------------------------------------

    def snapshot(self) -> dict:
        return {
            "request_id": self.request_id,
            "state": self.state,
            "detail": self.detail,
            "ack": self.ack,
            "probe_retries": self.probe_retries,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
        }
