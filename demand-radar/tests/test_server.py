from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import support
from demandradar.config import demo_config, save_config
from demandradar.leads import ingest_records
from demandradar.planner import mark_query_done
from demandradar.server import make_server
from demandradar.store import Workspace


class ServerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="demandradar-server-")
        self.ws = Workspace(Path(self.tmp.name) / "workspace").ensure()
        self.cfg = demo_config()
        save_config(self.ws.home, self.cfg)
        data = self.ws.load_leads()
        self.record = support.make_record(email="sales@acme.cn")
        result = ingest_records(data["leads"], [self.record], self.cfg)
        self.lead_id = result["ids"][0]
        self.ws.save_leads(data)
        history = self.ws.load_history()
        mark_query_done(history, query=self.record["query"], results=1)
        self.ws.save_history(history)
        self.httpd = make_server(self.ws, self.cfg, host="127.0.0.1", port=0)
        self.base = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=3)
        self.tmp.cleanup()

    def request(
        self,
        path: str,
        *,
        method: str = "GET",
        payload: object | None = None,
        raw_body: bytes | None = None,
        headers: dict[str, str] | None = None,
    ) -> tuple[int, dict[str, str], bytes]:
        data = raw_body
        req_headers = dict(headers or {})
        if payload is not None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            req_headers.setdefault("Content-Type", "application/json")
        req = urllib.request.Request(self.base + path, data=data, headers=req_headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=5) as response:
                return response.status, {k.lower(): v for k, v in response.headers.items()}, response.read()
        except urllib.error.HTTPError as exc:
            try:
                return exc.code, {k.lower(): v for k, v in exc.headers.items()}, exc.read()
            finally:
                exc.close()

    def json_request(self, path: str, **kwargs) -> tuple[int, dict]:
        status, _headers, body = self.request(path, **kwargs)
        return status, json.loads(body.decode("utf-8"))

    def test_health_and_static_dashboard(self) -> None:
        status, data = self.json_request("/health")
        self.assertEqual(status, 200)
        self.assertTrue(data["ok"])
        self.assertEqual(data["service"], "demand-radar")
        status, headers, body = self.request("/")
        html = body.decode("utf-8")
        self.assertEqual(status, 200)
        self.assertTrue(headers["content-type"].startswith("text/html"))
        self.assertEqual(headers["cache-control"], "no-store")
        self.assertEqual(headers["x-content-type-options"], "nosniff")
        self.assertIn("window.__DR_SERVED__ = true;", html)
        self.assertNotIn("__DR_DATA_JSON__", html)
        self.assertIn("求推荐", html)
        status, headers, body = self.request("/dashboard")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers["content-type"])

    def test_leads_and_stats_api(self) -> None:
        status, data = self.json_request("/api/leads")
        self.assertEqual(status, 200)
        self.assertEqual(len(data["leads"]), 1)
        self.assertEqual(data["leads"][0]["id"], self.lead_id)
        self.assertEqual(data["leads"][0]["reply"], "")
        self.assertEqual(data["stats"]["total"], 1)
        self.assertEqual(data["stats"]["queries"], {"planned": 1, "done": 1})
        self.assertIn("generated_at", data)
        status, stats = self.json_request("/api/stats")
        self.assertEqual(status, 200)
        self.assertEqual(stats["with_contacts"], 1)
        status, data = self.json_request("/missing")
        self.assertEqual(status, 404)
        self.assertFalse(data["ok"])

    def test_post_updates_status_and_notes_persist(self) -> None:
        status, data = self.json_request(
            "/api/update",
            method="POST",
            payload={"id": self.lead_id, "status": "replied", "notes": "对方已回复，约下周演示"},
            headers={"Origin": self.base},
        )
        self.assertEqual(status, 200)
        self.assertTrue(data["ok"])
        self.assertEqual(data["lead"]["status"], "replied")
        self.assertEqual(data["lead"]["notes"], "对方已回复，约下周演示")
        reloaded = self.ws.load_leads()["leads"][0]
        self.assertEqual(reloaded["status"], "replied")
        self.assertEqual(reloaded["notes"], "对方已回复，约下周演示")
        status, data = self.json_request("/api/leads")
        self.assertEqual(data["leads"][0]["status"], "replied")
        self.assertEqual(data["stats"]["by_status"]["replied"], 1)
        # A notes-only update keeps the current status.
        status, data = self.json_request("/api/update", method="POST", payload={"id": self.lead_id, "notes": "新备注"})
        self.assertEqual(status, 200)
        self.assertEqual(data["lead"]["status"], "replied")
        self.assertEqual(data["lead"]["notes"], "新备注")

    def test_post_rejects_bad_origin_type_json_and_fields(self) -> None:
        cases = [
            ({"id": self.lead_id, "status": "won"}, {"Origin": "https://evil.example"}, 403),
            ({"id": self.lead_id, "status": "won"}, {"Origin": "null"}, 403),
            ({"id": self.lead_id, "status": "won"}, {"Origin": "http://127.0.0.1:1"}, 403),
        ]
        for payload, headers, expected in cases:
            with self.subTest(headers=headers):
                status, data = self.json_request("/api/update", method="POST", payload=payload, headers=headers)
                self.assertEqual(status, expected)
                self.assertFalse(data["ok"])

        status, data = self.json_request(
            "/api/update",
            method="POST",
            raw_body=b'{"id":"x","status":"won"}',
            headers={"Content-Type": "text/plain"},
        )
        self.assertEqual(status, 415)

        for payload, expected in (
            ({}, 400),
            ({"id": self.lead_id}, 400),
            ({"id": "ld_missing", "status": "won"}, 404),
            ({"id": self.lead_id, "status": "not-valid"}, 400),
        ):
            with self.subTest(payload=payload):
                status, data = self.json_request("/api/update", method="POST", payload=payload)
                self.assertEqual(status, expected)
                self.assertFalse(data["ok"])

        status, data = self.json_request(
            "/api/update",
            method="POST",
            raw_body=b"{this is not json",
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 400)
        self.assertEqual(data["error"], "invalid json")
        status, data = self.json_request("/api/unknown", method="POST", payload={"id": self.lead_id, "status": "won"})
        self.assertEqual(status, 404)
        # Nothing in those rejected calls changed the stored lead.
        lead = self.ws.load_leads()["leads"][0]
        self.assertEqual(lead["status"], "new")

    def test_update_with_origin_and_charset_content_type(self) -> None:
        status, data = self.json_request(
            "/api/update",
            method="POST",
            raw_body=json.dumps({"id": self.lead_id, "status": "contacted"}).encode(),
            headers={"Content-Type": "application/json; charset=utf-8", "Origin": self.base},
        )
        self.assertEqual(status, 200)
        self.assertEqual(data["lead"]["status"], "contacted")


if __name__ == "__main__":
    unittest.main()
