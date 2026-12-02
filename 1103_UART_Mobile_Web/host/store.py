"""Latest sample, 180 point history and the page status derivation.

Rules from the assignment, encoded here so the page and the tests cannot
disagree about them:

* a failed sensor read keeps the previous values and flags an error;
* more than 7 s without a valid sample marks the data stale;
* a closed port must never be shown as "normal";
* at most 180 samples are kept and nothing survives a restart.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from typing import Deque, Dict, List, Optional

from protocol import HISTORY_MAX, STALE_AFTER_S


class Store:
    def __init__(self, history_max: int = HISTORY_MAX, stale_after: float = STALE_AFTER_S):
        self._lock = threading.RLock()
        self._history: Deque[Dict] = deque(maxlen=history_max)
        self._latest: Optional[Dict] = None
        self._last_error: Optional[Dict] = None
        self._connected = False
        self._port = ""
        self._link_error = ""
        self._reconnects = 0
        self._stale_after = stale_after
        self._simulated = False
        self._boot_count = 0
        self.stale_after = stale_after

    # -- inputs ------------------------------------------------------------

    def record_sample(self, seq: int, t10: int, h10: int, clock: int, now: float) -> Dict:
        """ENV line: a valid DHT11 sample, recv time stamped by the PC."""
        item = {
            "seq": seq,
            "t": t10 / 10.0,
            "h": h10 / 10.0,
            "device_clock": "%02d:%02d:%02d" % (clock // 10000, (clock // 100) % 100, clock % 100),
            "recv_ts": now,
            "recv_time": time.strftime("%H:%M:%S", time.localtime(now)),
        }
        with self._lock:
            self._latest = item
            self._last_error = None
            self._history.append({"t": item["t"], "h": item["h"], "ts": now})
        return item

    def record_error(self, seq: int, code: str, now: float) -> None:
        with self._lock:
            self._last_error = {"seq": seq, "code": code, "ts": now}

    def record_boot(self, proto: str, mcu: str) -> None:
        with self._lock:
            self._boot_count += 1

    def set_link(self, connected: bool, port: str = "", error: str = "") -> None:
        with self._lock:
            if self._connected and not connected:
                self._reconnects += 1
            self._connected = connected
            self._port = port
            self._link_error = error

    def set_simulated(self, flag: bool) -> None:
        with self._lock:
            self._simulated = flag

    # -- outputs -----------------------------------------------------------

    def state(self, now: float) -> str:
        with self._lock:
            if not self._connected:
                return "DISCONNECTED"
            if self._latest is None:
                return "NO_DATA"
            age = now - self._latest["recv_ts"]
            if age > self._stale_after:
                return "STALE"
            if self._last_error is not None and self._last_error["ts"] >= self._latest["recv_ts"]:
                return "ERROR"
            return "OK"

    def snapshot(self, now: float, sync: Optional[Dict] = None, server: Optional[Dict] = None) -> Dict:
        with self._lock:
            state = self.state(now)
            latest = dict(self._latest) if self._latest else None
            age = (now - latest["recv_ts"]) if latest else None
            error = dict(self._last_error) if self._last_error else None
            history = list(self._history)
            return {
                "server": server or {},
                "simulated": self._simulated,
                "device": {
                    "connected": self._connected,
                    "port": self._port,
                    "error": self._link_error,
                    "reconnects": self._reconnects,
                    "boots": self._boot_count,
                },
                "sample": latest,
                "history": history,
                "history_max": self._history.maxlen,
                "status": {
                    "state": state,
                    "age_s": round(age, 2) if age is not None else None,
                    "stale_after_s": self._stale_after,
                    "error": error,
                },
                "sync": sync or {},
            }

    def history_points(self) -> List[Dict]:
        with self._lock:
            return list(self._history)

    def latest_sample(self) -> Optional[Dict]:
        with self._lock:
            return dict(self._latest) if self._latest else None

    def clear(self) -> None:
        with self._lock:
            self._history.clear()
            self._latest = None
            self._last_error = None
