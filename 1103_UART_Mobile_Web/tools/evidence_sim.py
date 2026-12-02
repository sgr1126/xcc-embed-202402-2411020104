"""Collect end-to-end evidence in software simulation mode.

Starts gateway.py --simulate on the real ports (8765 / 8766 / 9000), drives the
page API the way the browser does, and writes the transcripts to evidence/.
Everything recorded here is labelled SIMULATION: it proves the software path,
not the DHT11 sensor.

    python tools/evidence_sim.py
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EVIDENCE = os.path.join(ROOT, "evidence")
LAN = 8765
LOOPBACK = 8766
STREAM = 9000


def http_get(url, timeout=5.0):
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return response.status, dict(response.headers), response.read()


def http_post(url, timeout=5.0):
    request = urllib.request.Request(url, data=b"", method="POST")
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.status, dict(response.headers), response.read()


def wait_health(deadline_s=20.0):
    end = time.time() + deadline_s
    while time.time() < end:
        try:
            status, _, body = http_get("http://127.0.0.1:%d/api/health" % LAN, timeout=1.0)
            if status == 200:
                return json.loads(body)
        except Exception:
            pass
        time.sleep(0.3)
    raise SystemExit("gateway did not become healthy")


class StreamReader:
    """Keeps the port-9000 socket open across the sync so ACK/TIME is captured."""

    def __init__(self, port=STREAM):
        self._sock = socket.create_connection(("127.0.0.1", port), timeout=2.0)
        self._sock.settimeout(0.3)
        self._buffer = b""

    def read(self, seconds):
        end = time.time() + seconds
        while time.time() < end:
            try:
                chunk = self._sock.recv(4096)
            except socket.timeout:
                continue
            if not chunk:
                break
            self._buffer += chunk
        lines = []
        while b"\n" in self._buffer:
            raw, self._buffer = self._buffer.split(b"\n", 1)
            text = raw.decode("ascii", errors="replace").strip()
            if text:
                lines.append(text)
        return lines

    def close(self):
        try:
            self._sock.close()
        except OSError:
            pass


def main():
    os.makedirs(EVIDENCE, exist_ok=True)
    log_path = os.path.join(EVIDENCE, "sim_gateway.log")
    log = open(log_path, "w", encoding="utf-8")

    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    proc = subprocess.Popen(
        [sys.executable, "-u", "host/gateway.py", "--simulate",
         "--port", str(LAN), "--loopback-port", str(LOOPBACK),
         "--stream-port", str(STREAM)],
        cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, env=env,
    )

    try:
        health = wait_health()
        print("health:", json.dumps(health, ensure_ascii=False))

        # Let the simulator publish a couple of samples so the history is real.
        time.sleep(5.0)

        status, headers, body = http_get("http://127.0.0.1:%d/api/data" % LAN)
        data = json.loads(body)
        with open(os.path.join(EVIDENCE, "sim_api_data.json"), "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
        print("api/data state=%s sample=%s history=%d" % (
            data["status"]["state"], data["sample"], len(data["history"])))

        # Loopback listener must serve the same payload.
        _, _, loop_body = http_get("http://127.0.0.1:%d/api/data" % LOOPBACK)
        loop_data = json.loads(loop_body)
        print("loopback port %d agrees on state: %s" % (
            LOOPBACK, loop_data["status"]["state"] == data["status"]["state"]))

        # Raw line stream stays connected through the sync, so the ACK/TIME
        # exchange appears in the captured transcript.
        reader = StreamReader()
        stream_before = reader.read(2.5)

        sync_status, _, sync_body = http_post("http://127.0.0.1:%d/api/sync" % LAN)
        sync_reply = json.loads(sync_body)
        print("POST /api/sync ->", sync_status, sync_reply["state"],
              "request_id", sync_reply["request_id"])

        deadline = time.time() + 8.0
        final = None
        while time.time() < deadline:
            _, _, body = http_get("http://127.0.0.1:%d/api/data" % LAN)
            snap = json.loads(body)
            sync = snap["sync"]
            if sync.get("request_id") == sync_reply["request_id"] and \
                    sync.get("state") in ("confirmed", "failed"):
                final = snap
                break
            time.sleep(0.05)

        stream_after = reader.read(2.0)
        reader.close()

        with open(os.path.join(EVIDENCE, "sim_sync_flow.txt"), "w", encoding="utf-8") as fh:
            fh.write("POST /api/sync -> HTTP %d\n" % sync_status)
            fh.write(json.dumps(sync_reply, ensure_ascii=False, indent=2) + "\n\n")
            if final is None:
                fh.write("NO FINAL STATE (timeout)\n")
            else:
                fh.write("final sync state: %s\n" % final["sync"]["state"])
                fh.write("detail          : %s\n" % final["sync"]["detail"])
                fh.write("ack             : %s\n" % final["sync"]["ack"])
                fh.write("HTTP 202 alone   : not treated as success\n")
        print("sync final:", None if final is None else final["sync"])

        with open(os.path.join(EVIDENCE, "sim_stream_9000.txt"), "w", encoding="utf-8") as fh:
            fh.write("== before sync ==\n")
            fh.write("\n".join(stream_before) + "\n\n")
            fh.write("== after sync ==\n")
            fh.write("\n".join(stream_after) + "\n")
        print("stream lines before=%d after=%d" % (len(stream_before), len(stream_after)))

        with open(os.path.join(EVIDENCE, "sim_summary.txt"), "w", encoding="utf-8") as fh:
            fh.write("MODE: software simulation (SimulatedDevice), NOT hardware\n")
            fh.write("gateway: 8765 LAN, 8766 loopback, 9000 raw lines\n")
            fh.write("health : %s\n" % json.dumps(health, ensure_ascii=False))
            fh.write("state  : %s\n" % data["status"]["state"])
            fh.write("sample : %s\n" % json.dumps(data["sample"], ensure_ascii=False))
            fh.write("history: %d points\n" % len(data["history"]))
            fh.write("sync   : %s\n" % json.dumps(final["sync"] if final else None,
                                                    ensure_ascii=False))
            fh.write("stream : %d lines captured on 9000\n" %
                     (len(stream_before) + len(stream_after)))
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        log.close()
    print("evidence written to", EVIDENCE)


if __name__ == "__main__":
    main()
