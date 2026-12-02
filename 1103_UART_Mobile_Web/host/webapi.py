"""HTTP API, the LAN/loopback listeners and the raw line stream on port 9000.

Port layout (documented in the report):

  8765  HTTP, bound to 0.0.0.0   - the phone reaches this through the hotspot
  8766  HTTP, bound to 127.0.0.1 - loopback only, for the PC itself
  9000  raw text lines, read only - debugging/second consumer (telnet)
"""

from __future__ import annotations

import json
import os
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import List, Optional
from urllib.parse import urlparse

from protocol import Line
from store import Store

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")


def lan_ip() -> str:
    """Best effort local IPv4 used by the phone; never opens a connection."""
    for target in ("192.168.137.1", "8.8.8.8"):
        try:
            probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                probe.connect((target, 9))
                ip = probe.getsockname()[0]
                if ip and not ip.startswith("127."):
                    return ip
            finally:
                probe.close()
        except OSError:
            continue
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith("127."):
                return ip
    except OSError:
        pass
    return "127.0.0.1"


class StreamServer:
    """Read-only fan-out of the raw protocol lines, one line per TCP client."""

    def __init__(self, host: str, port: int) -> None:
        self.host = host
        self.port = port
        self._clients: List[socket.socket] = []
        self._lock = threading.Lock()
        self._sock: Optional[socket.socket] = None
        self._thread: Optional[threading.Thread] = None
        self._running = False

    def start(self) -> None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((self.host, self.port))
        sock.listen(8)
        sock.settimeout(1.0)
        self._sock = sock
        self._running = True
        self._thread = threading.Thread(target=self._accept_loop, name="stream", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._running = False
        if self._sock is not None:
            try:
                self._sock.close()
            finally:
                self._sock = None
        with self._lock:
            for client in self._clients:
                try:
                    client.close()
                except OSError:
                    pass
            self._clients.clear()

    def publish(self, line: Line) -> None:
        payload = (line.raw + "\n").encode("ascii", errors="replace")
        with self._lock:
            dead = []
            for client in self._clients:
                try:
                    client.sendall(payload)
                except OSError:
                    dead.append(client)
            for client in dead:
                try:
                    client.close()
                except OSError:
                    pass
                self._clients.remove(client)

    def _accept_loop(self) -> None:
        while self._running and self._sock is not None:
            try:
                conn, _addr = self._sock.accept()
            except (socket.timeout, OSError):
                continue
            conn.settimeout(0.5)
            with self._lock:
                self._clients.append(conn)
            try:
                conn.sendall(b"# 1103_UART_Mobile_Web raw stream, lines are read only\r\n")
            except OSError:
                pass


class Api:
    def __init__(self, store: Store, link, ports: dict) -> None:
        self.store = store
        self.link = link
        self.ports = ports
        self.ip = lan_ip()
        self.started_at = time.time()

    def server_info(self, port: int) -> dict:
        return {
            "http_port": port,
            "lan_port": self.ports.get("lan", port),
            "loopback_port": self.ports.get("loopback"),
            "stream_port": self.ports.get("stream"),
            "ip": self.ip,
            "hostname": socket.gethostname(),
            "started_at": self.started_at,
            "uptime_s": round(time.time() - self.started_at, 1),
            "started_local": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(self.started_at)),
        }

    def data(self, port: int) -> dict:
        now = time.time()
        return self.store.snapshot(now, self.link.snapshot(), self.server_info(port))

    def post_sync(self) -> dict:
        rid = self.link.request_sync()
        # 202 only means "accepted and queued": the page must wait for the
        # TIME confirmation before it claims success.
        return {
            "request_id": rid,
            "state": "queued",
            "accepted_at": time.time(),
            "note": "queued; success requires a TIME,<n>,OK,APPLIED line from the board",
        }

    def post_rotate(self, index: int) -> dict:
        try:
            self.link.request_rotation(index)
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
        return {"ok": True, "index": index, "note": "LIVE; wait for the ROT line"}


class Handler(BaseHTTPRequestHandler):
    server_version = "1103UartMobileWeb/1.0"
    api: Api = None            # injected
    quiet = True

    def log_message(self, fmt, *args):  # noqa: A003 - stdlib signature
        if not self.quiet:
            BaseHTTPRequestHandler.log_message(self, fmt, *args)

    def _send(self, code: int, body: bytes, content_type: str, extra=None) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
        self.send_header("Pragma", "no-cache")
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, code: int, payload: dict) -> None:
        self._send(code, json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def do_GET(self):  # noqa: N802 - stdlib naming
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            return self._static("index.html", "text/html; charset=utf-8")
        if path == "/api/data":
            return self._json(200, self.api.data(self.server.server_port))
        if path == "/api/sync":
            return self._json(200, self.api.link.snapshot())
        if path == "/api/health":
            snap = self.api.data(self.server.server_port)
            return self._json(200, {
                "ok": True,
                "state": snap["status"]["state"],
                "connected": snap["device"]["connected"],
                "simulated": snap["simulated"],
                "uptime_s": snap["server"]["uptime_s"],
            })
        if path == "/favicon.ico":
            return self._send(204, b"", "image/x-icon")
        return self._json(404, {"error": "not found", "path": path})

    def do_POST(self):  # noqa: N802 - stdlib naming
        path = urlparse(self.path).path
        query = urlparse(self.path).query
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        if path == "/api/sync":
            return self._json(202, self.api.post_sync())
        if path == "/api/rotate":
            index = None
            if body:
                try:
                    index = int(json.loads(body.decode("utf-8")).get("index"))
                except (ValueError, TypeError, json.JSONDecodeError):
                    index = None
            if index is None:
                for part in query.split("&"):
                    key, _, value = part.partition("=")
                    if key == "index" and value.isdigit():
                        index = int(value)
            if index is None:
                return self._json(400, {"ok": False, "error": "index 0..3 required"})
            result = self.api.post_rotate(index)
            return self._json(200 if result.get("ok") else 400, result)
        return self._json(404, {"error": "not found", "path": path})

    def _static(self, name: str, content_type: str) -> None:
        full = os.path.join(STATIC_DIR, name)
        try:
            with open(full, "rb") as handle:
                body = handle.read()
        except OSError:
            return self._json(500, {"error": "static file missing", "file": name})
        return self._send(200, body, content_type)


class WebServer:
    def __init__(self, api: Api, lan_port: int, loopback_port: Optional[int] = None) -> None:
        self.api = api
        self.servers: List[ThreadingHTTPServer] = []
        self.threads: List[threading.Thread] = []
        handler = type("BoundHandler", (Handler,), {"api": api})
        self._handler = handler
        self._lan_port = lan_port
        self._loopback_port = loopback_port

    def start(self) -> None:
        specs = [("0.0.0.0", self._lan_port)]
        if self._loopback_port:
            specs.append(("127.0.0.1", self._loopback_port))
        for host, port in specs:
            server = ThreadingHTTPServer((host, port), self._handler)
            server.daemon_threads = True
            self.servers.append(server)
            thread = threading.Thread(target=server.serve_forever, name="http-%d" % port,
                                      daemon=True)
            thread.start()
            self.threads.append(thread)

    def stop(self) -> None:
        for server in self.servers:
            try:
                server.shutdown()
                server.server_close()
            except Exception:
                pass
