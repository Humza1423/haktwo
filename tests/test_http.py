"""Exercise the actual loopback handler without loading a project archive."""

import io
import json
import threading
import unittest
from http.client import HTTPConnection
from http.server import HTTPServer
from unittest.mock import patch

from app import Handler
from events import ROOT, catalog, events, ingest


class HttpTests(unittest.TestCase):
    def setUp(self):
        server = HTTPServer(("127.0.0.1", 0), Handler)
        self.addCleanup(server.server_close)
        self.log = io.StringIO()
        logs = patch("sys.stderr", self.log)
        logs.start()
        self.addCleanup(logs.stop)
        with catalog() as db:
            ingest(db, (ROOT / "events.csv").read_text())
            server.items = events(db)
        db.close()
        server.index = None
        self.port = server.server_port
        job = threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True)
        job.start()
        self.addCleanup(job.join, 2)
        self.addCleanup(server.shutdown)

    def request(self, path, headers=None, method="GET"):
        con = HTTPConnection("127.0.0.1", self.port, timeout=4)
        try:
            con.request(method, path, headers=headers or {})
            r = con.getresponse()
            return r.status, r.read()
        finally:
            con.close()

    def test_selection_is_private(self):
        status, body = self.request("/saved.ics?id=mc14&id=delta13")
        self.assertEqual(status, 200)
        self.assertEqual(body.count(b"BEGIN:VEVENT"), 2)
        self.assertNotIn("mc14", self.log.getvalue())
        self.assertNotIn("delta13", self.log.getvalue())

    def test_plan(self):
        for hours, kept in ((48, ["delta13", "mc14"]), (168, ["delta13"])):
            path = f"/plan?id=hackcanada27&id=delta13&id=mc14&pin=delta13&hours={hours}"
            status, body = self.request(path)
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(body)["keep"], kept)

    def test_unknown_event_rejected(self):
        for url in (
            "/saved.ics",
            "/saved.ics?id=mc14&id=missing",
            "/plan?id=mc14&pin=delta13",
            "/plan?id=mc14&hours=3",
        ):
            self.assertEqual(self.request(url)[0], 400)

    def test_no_optional_index(self):
        self.assertEqual(json.loads(self.request("/features")[1]), {"search": False})
        self.assertEqual(self.request("/projects", method="POST")[0], 404)

    def test_loopback_origin_and_host(self):
        for headers in ({"Origin": "https://example.org"}, {"Host": "example.org"}):
            self.assertEqual(self.request("/events", headers)[0], 403)
