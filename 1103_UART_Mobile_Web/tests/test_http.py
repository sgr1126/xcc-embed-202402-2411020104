"""HTTP contract tests against a real server on an ephemeral port.

These cover the parts the browser depends on: the JSON shape, the page being
served, 202-on-POST, and the rule that only a TIME confirmation is success.
"""

import json
import os
import sys
import time
import unittest
import urllib.error
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "host"))

from link import DeviceLink
from simdevice import SimulatedDevice
from store import Store
from webapi import Api, WebServer


def wait_for(predicate, timeout=3.0, interval=0.02):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return predicate()


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.device = SimulatedDevice(auto_samples=False)
        cls.store = Store()
        cls.link = DeviceLink(cls.device, cls.store)
        api = Api(cls.store, cls.link, {"lan": 0, "loopback": None, "stream": None})
        cls.web = WebServer(api, 0, None)
        cls.web.start()
        cls.link.start()
        cls.port = cls.web.servers[0].server_port
        cls.base = "http://127.0.0.1:%d" % cls.port
        if not wait_for(lambda: cls.store.snapshot(time.time())["device"]["connected"]):
            raise RuntimeError("link did not connect")

    @classmethod
    def tearDownClass(cls):
        cls.link.stop()
        cls.web.stop()

    def get(self, path):
        with urllib.request.urlopen(self.base + path, timeout=5) as response:
            return response.status, response.headers, response.read()

    def test_index_page_is_served(self):
        status, headers, body = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers["Content-Type"])
        text = body.decode("utf-8")
        self.assertIn("温室环境监测", text)
        self.assertIn("/api/data", text)

    def test_api_data_shape(self):
        self.device.emit_sample(265, 580)
        self.assertTrue(wait_for(lambda: self.store.latest_sample() is not None))
        status, headers, body = self.get("/api/data")
        self.assertEqual(status, 200)
        self.assertIn("no-store", headers["Cache-Control"])
        data = json.loads(body)
        for key in ("server", "device", "sample", "history", "status", "sync", "simulated"):
            self.assertIn(key, data)
        self.assertEqual(data["status"]["state"], "OK")
        self.assertEqual(data["sample"]["t"], 26.5)
        self.assertEqual(data["server"]["http_port"], self.port)
        self.assertTrue(data["simulated"])

    def test_post_sync_returns_202_then_confirms(self):
        self.device.emit_sample(260, 570)
        request = urllib.request.Request(self.base + "/api/sync", data=b"", method="POST")
        with urllib.request.urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 202)
            payload = json.loads(response.read())
        self.assertEqual(payload["state"], "queued")
        self.assertIn("request_id", payload)

        rid = payload["request_id"]

        def confirmed():
            _, _, body = self.get("/api/data")
            sync = json.loads(body)["sync"]
            return sync.get("request_id") == rid and sync.get("state") == "confirmed"

        self.assertTrue(wait_for(confirmed, timeout=4.0))

    def test_health_and_404(self):
        status, _, body = self.get("/api/health")
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(body)["ok"])

        try:
            self.get("/nope")
            self.fail("404 expected")
        except urllib.error.HTTPError as exc:
            try:
                self.assertEqual(exc.code, 404)
            finally:
                exc.close()

    def test_post_rotate_reaches_the_board(self):
        body = json.dumps({"index": 1}).encode("utf-8")
        request = urllib.request.Request(
            self.base + "/api/rotate", data=body, method="POST",
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertTrue(json.loads(response.read())["ok"])

        def rotated():
            _, _, payload = self.get("/api/data")
            return json.loads(payload)["sync"].get("rotation") == 1

        self.assertTrue(wait_for(rotated, timeout=3.0))

    def test_post_rotate_rejects_bad_index(self):
        body = json.dumps({"index": 9}).encode("utf-8")
        request = urllib.request.Request(
            self.base + "/api/rotate", data=body, method="POST",
            headers={"Content-Type": "application/json"})
        try:
            urllib.request.urlopen(request, timeout=5)
            self.fail("400 expected")
        except urllib.error.HTTPError as exc:
            try:
                self.assertEqual(exc.code, 400)
            finally:
                exc.close()

    def test_favicon_is_quiet(self):
        try:
            status, _, _ = self.get("/favicon.ico")
            self.assertIn(status, (204, 200))
        except urllib.error.HTTPError as exc:
            self.assertEqual(exc.code, 204)


if __name__ == "__main__":
    unittest.main(verbosity=2)
