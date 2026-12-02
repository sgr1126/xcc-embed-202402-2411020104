"""In-process emulator of the board, used for software simulation.

It implements exactly the same line protocol as the firmware, including the
per-byte acknowledge counter and the all-0xFF probe handling, so the gateway,
the page and the tests can be exercised end to end without a board.

Everything produced this way is labelled "simulated" in the API and on the
page: the assignment forbids passing software simulation off as a real
hardware measurement.
"""

from __future__ import annotations

import queue
import random
import threading
import time
from typing import Optional

from protocol import FRAME_LEN, PROBE_BYTE, make_frame
from transport import Transport


class SimulatedDevice(Transport):
    name = "simulator"
    simulated = True

    def __init__(self, sample_interval: float = 2.0, auto_samples: bool = True,
                 seed: Optional[int] = None) -> None:
        self.sample_interval = sample_interval
        self.auto_samples = auto_samples
        self._rng = random.Random(seed)
        self._out: "queue.Queue[bytes]" = queue.Queue()
        self._lock = threading.Lock()
        self._open = False
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()

        self._ack = 0
        self._frame = bytearray()
        self._cmd = None
        self.rotation = 0
        self._clock = time.localtime()
        self._base = time.monotonic()
        self._temp10 = 265
        self._humi10 = 580

        # Fault injection knobs, used by the tests and by the T7/T9 rehearsal.
        self.mute = False            # stop emitting ENV, keeps answering
        self.fail_reads = False      # emit ERR instead of ENV
        self.break_ack = False       # skip an acknowledge to break the sequence

    # -- Transport ---------------------------------------------------------

    def open(self) -> None:
        with self._lock:
            if self._open:
                return
            self._open = True
        self._emit("BOOT,2,STM32F407ZET6")
        self._emit("ROT,%d" % self.rotation)
        if self.auto_samples:
            self._stop.clear()
            self._thread = threading.Thread(target=self._sample_loop, daemon=True)
            self._thread.start()

    def close(self) -> None:
        self._open = False
        self._stop.set()
        thread = self._thread
        if thread is not None:
            thread.join(timeout=1.0)
            self._thread = None

    def read(self, timeout: float = 0.05) -> bytes:
        try:
            return self._out.get(timeout=timeout)
        except queue.Empty:
            return b""

    def write(self, data: bytes) -> None:
        with self._lock:
            if not self._open:
                raise IOError("simulator is closed")
            for byte in data:
                self._ack = (self._ack + 1) % 256
                if not self.break_ack:
                    self._emit("ACK,%d" % self._ack)
                if byte == PROBE_BYTE:
                    # Marker, not data: drop the partial frame and report it.
                    self._frame.clear()
                    self._emit("TIME,%d,INVALID,PROBE" % self._ack)
                    continue
                if byte == 0xFE:
                    self._cmd = "escape"
                    continue
                if self._cmd == "escape":
                    self._cmd = "rotate" if byte == ord("R") else None
                    continue
                if self._cmd == "rotate":
                    self._cmd = None
                    if 0 <= byte < 4:
                        self.rotation = byte
                        self._emit("ROT,%d" % byte)
                    continue
                self._frame.append(byte)
                if len(self._frame) >= FRAME_LEN:
                    frame = bytes(self._frame)
                    self._frame.clear()
                    self._on_frame(frame)

    @property
    def is_open(self) -> bool:
        return self._open

    # -- device behaviour --------------------------------------------------

    def _emit(self, line: str) -> None:
        self._out.put((line + "\r\n").encode("ascii"))

    def _on_frame(self, frame: bytes) -> None:
        if frame == bytes([PROBE_BYTE]) * FRAME_LEN:
            self._emit("TIME,%d,INVALID,PROBE" % self._ack)
            return
        if self._apply(frame):
            self._emit("TIME,%d,OK,APPLIED" % self._ack)
            return
        year, month, day, week, hour, minute, second = frame
        if month < 1 or month > 12:
            reason = "BAD_MONTH"
        elif not 1 <= day <= 31:
            reason = "BAD_DAY"
        elif not 1 <= week <= 7:
            reason = "BAD_WEEK"
        elif hour > 23:
            reason = "BAD_HOUR"
        elif minute > 59:
            reason = "BAD_MIN"
        elif second > 59:
            reason = "BAD_SEC"
        else:
            reason = "BAD_DAY"
        self._emit("TIME,%d,INVALID,%s" % (self._ack, reason))

    def _apply(self, frame: bytes) -> bool:
        year, month, day, week, hour, minute, second = frame
        if year > 99 or not 1 <= month <= 12 or not 1 <= day <= 31:
            return False
        if not 1 <= week <= 7 or hour > 23 or minute > 59 or second > 59:
            return False
        self._clock = time.struct_time(
            (2000 + year, month, day, hour, minute, second, week - 1, 0, -1)
        )
        return True

    def _sample_loop(self) -> None:
        while not self._stop.wait(self.sample_interval):
            if self.mute:
                continue
            self._temp10 = max(150, min(380, self._temp10 + self._rng.randint(-3, 3)))
            self._humi10 = max(200, min(950, self._humi10 + self._rng.randint(-5, 5)))
            if self.fail_reads:
                self.emit_error("TIMEOUT")
            else:
                self.emit_sample(self._temp10, self._humi10)

    def emit_sample(self, t10: int, h10: int) -> None:
        clock = self._clock
        stamp = clock.tm_hour * 10000 + clock.tm_min * 100 + clock.tm_sec
        self._temp10 = t10
        self._humi10 = h10
        with self._lock:
            self._emit("ENV,%d,%d,%d,%06d" % (self._seq(), t10, h10, stamp))

    def emit_error(self, code: str = "TIMEOUT") -> None:
        with self._lock:
            self._emit("ERR,%d,%s" % (self._seq(), code))

    def prime(self, residue: bytes) -> None:
        """Leave stray bytes in the receiver, as a lost/partial frame would."""
        with self._lock:
            self._frame.extend(residue)

    def _seq(self) -> int:
        return int(time.monotonic() - self._base)

    def __repr__(self) -> str:
        return "<SimulatedDevice ack=%d>" % self._ack


class ScriptedDevice(Transport):
    """Replays a fixed script of lines, for parser and timeout tests."""

    name = "scripted"

    def __init__(self, script=None) -> None:
        self._script = list(script or [])
        self._out: "queue.Queue[bytes]" = queue.Queue()
        self._open = False
        self.written = bytearray()

    def open(self) -> None:
        self._open = True

    def close(self) -> None:
        self._open = False

    def read(self, timeout: float = 0.05) -> bytes:
        try:
            return self._out.get(timeout=timeout)
        except queue.Empty:
            return b""

    def write(self, data: bytes) -> None:
        self.written.extend(data)

    @property
    def is_open(self) -> bool:
        return self._open

    def push(self, line: str) -> None:
        self._out.put((line + "\r\n").encode("ascii"))

    def push_raw(self, data: bytes) -> None:
        self._out.put(data)
