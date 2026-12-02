"""Background link: open the port, decode lines, run the sync handshake.

One thread owns the transport.  HTTP threads only push work into a queue and
read the store, so a blocking read can never freeze a browser request.
"""

from __future__ import annotations

import queue
import threading
import time
from typing import Callable, Optional

from protocol import Line, LineParser, SyncEngine, make_frame
from store import Store
from transport import Transport


class DeviceLink:
    def __init__(self, transport: Transport, store: Store,
                 on_line: Optional[Callable[[Line], None]] = None,
                 auto_sync_seconds: float = 60.0) -> None:
        self.transport = transport
        self.store = store
        self.on_line = on_line
        self.parser = LineParser()
        self.sync = SyncEngine(self._send)
        self.auto_sync_seconds = auto_sync_seconds
        self.rotation: Optional[int] = None
        self._next_auto = 0.0
        self.counters = {
            "lines": 0,
            "env": 0,
            "err": 0,
            "ack": 0,
            "time_ok": 0,
            "time_bad": 0,
            "bad_lines": 0,
        }
        self._requests: "queue.Queue[int]" = queue.Queue()
        self._next_request = 0
        self._thread: Optional[threading.Thread] = None
        self._running = False
        self._lock = threading.Lock()

    # -- lifecycle ---------------------------------------------------------

    def start(self) -> None:
        with self._lock:
            if self._running:
                return
            self._running = True
        self._thread = threading.Thread(target=self._loop, name="device-link", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._running = False
        thread = self._thread
        if thread is not None:
            thread.join(timeout=2.0)
            self._thread = None
        try:
            self.transport.close()
        except Exception:
            pass
        self.store.set_link(False, self.transport.name, "gateway stopped")

    # -- public API used by the HTTP layer ---------------------------------

    def request_sync(self) -> int:
        with self._lock:
            self._next_request += 1
            rid = self._next_request
        self._requests.put(rid)
        return rid

    def request_rotation(self, index: int) -> None:
        """Ask the board to change its LCD scan direction (0..3, live)."""
        if not 0 <= index <= 3:
            raise ValueError("rotation index must be 0..3")
        self.transport.write(bytes([0xFE, ord("R"), index]))

    def snapshot(self) -> dict:
        snap = self.sync.snapshot()
        snap["queue"] = self._requests.qsize()
        snap["auto_sync_s"] = self.auto_sync_seconds
        snap["rotation"] = self.rotation
        return snap

    # -- internals ---------------------------------------------------------

    def _send(self, data: bytes) -> None:
        self.transport.write(data)

    def _loop(self) -> None:
        backoff = 0.0
        while self._running:
            if not self.transport.is_open:
                try:
                    self.transport.open()
                    self.store.set_link(True, self.transport.name, "")
                    self.store.set_simulated(bool(getattr(self.transport, "simulated", False)))
                    self._next_auto = time.time() + 1.0   # sync once shortly after connect
                    backoff = 0.0
                except Exception as exc:          # port busy, unplugged, ...
                    self.store.set_link(False, self.transport.name, str(exc))
                    time.sleep(backoff if backoff else 1.0)
                    backoff = min(3.0, (backoff or 1.0) * 1.5)
                    continue

            try:
                data = self.transport.read(0.1)
            except Exception as exc:
                # Unplugged cable, USB re-enumeration, port closed by the OS.
                self.store.set_link(False, self.transport.name, str(exc))
                try:
                    self.transport.close()
                except Exception:
                    pass
                continue

            if data:
                now = time.time()
                for line in self.parser.feed(data):
                    self._dispatch(line, now)

            now = time.time()
            self.sync.poll(now)
            self._pump_requests(now)
            self._pump_auto_sync(now)

    def _pump_auto_sync(self, now: float) -> None:
        """Keep the board clock on PC time without any user action.

        The board has no RTC and resets to 2026-01-01, so the display would
        otherwise sit at the power-on value until somebody clicked the button.
        A sync is queued one second after the port opens and then once per
        interval; manual requests keep working and simply share the queue.
        """
        if self.auto_sync_seconds <= 0 or not self.transport.is_open:
            return
        if self.sync.state in (SyncEngine.WAIT_PROBE, SyncEngine.WAIT_FRAME):
            return
        if now < self._next_auto:
            return
        self._next_auto = now + self.auto_sync_seconds
        self.request_sync()

    def _pump_requests(self, now: float) -> None:
        if self.sync.state in (SyncEngine.WAIT_PROBE, SyncEngine.WAIT_FRAME):
            return
        try:
            rid = self._requests.get_nowait()
        except queue.Empty:
            return
        try:
            frame = make_frame(time.localtime(now))
            self.sync.start(frame, now, request_id=rid)
        except Exception as exc:
            self.sync.fail("cannot start sync: %s" % exc, now)

    def _dispatch(self, line: Line, now: float) -> None:
        self.counters["lines"] += 1
        if line.kind == "ENV":
            self.counters["env"] += 1
            self.store.record_sample(
                int(line.fields[1]), int(line.fields[2]), int(line.fields[3]),
                int(line.fields[4]), now,
            )
        elif line.kind == "ERR":
            self.counters["err"] += 1
            self.store.record_error(int(line.fields[1]), line.fields[2], now)
        elif line.kind == "ACK":
            self.counters["ack"] += 1
            self.sync.on_ack(int(line.fields[1]))
        elif line.kind == "TIME":
            ack = int(line.fields[1])
            result, reason = line.fields[2], line.fields[3]
            if result == "OK":
                self.counters["time_ok"] += 1
            else:
                self.counters["time_bad"] += 1
            self.sync.on_time(ack, result, reason, now)
        elif line.kind == "BOOT":
            self.store.record_boot(line.fields[1], line.fields[2])
        elif line.kind == "ROT":
            self.rotation = int(line.fields[1])

        if self.on_line is not None:
            self.on_line(line)
