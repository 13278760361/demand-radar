from __future__ import annotations

import copy
import socket
import threading
import unittest
import urllib.request
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

import support
from demandradar import enrich
from demandradar.config import demo_config
from demandradar.enrich import (
    UnsafeURLError,
    _decode_body,
    _request,
    _SafeRedirectHandler,
    enrich_leads,
    enrich_one,
    parse_page,
    robots_allowed,
    select_enrichment_targets,
    validate_fetch_url,
)
from demandradar.leads import normalize_record


class FixtureHandler(BaseHTTPRequestHandler):
    robots_mode = "ok"
    hits: list[str] = []

    def do_GET(self) -> None:  # noqa: N802
        type(self).hits.append(self.path)
        if self.path == "/robots.txt":
            if self.robots_mode == "404":
                self.send_response(404)
                self.end_headers()
                return
            if self.robots_mode == "500":
                self.send_response(500)
                self.end_headers()
                return
            body = (
                "User-agent: *\n"
                "Disallow: /private\n"
                "Allow: /\n"
            ).encode("utf-8")
            self._send(200, body, "text/plain; charset=utf-8")
            return
        if self.path == "/ok/post":
            body = (
                '<!doctype html><html><head><title>独立站客服自动化求助</title>'
                '<meta name="description" content="独立站客服自动化，求推荐工具。"></head>'
                '<body><h1>求推荐客服机器人</h1>'
                '<p>邮箱：<a href="mailto:Sales@Acme.cn">Sales@Acme.cn</a>，'
                '电话：<a href="tel:+8613800138000">+86 138 0013 8000</a></p>'
                '<a href="https://t.me/demo_user">Telegram</a> '
                '<a href="https://wa.me/8613900139000">WhatsApp</a></body></html>'
            ).encode("utf-8")
            self._send(200, body, "text/html; charset=utf-8")
            return
        if self.path == "/ok/json":
            self._send(200, b'{"email":"should-not@acme.cn"}', "application/json")
            return
        if self.path == "/private/post":
            self._send(200, b"<html><body>private</body></html>", "text/html; charset=utf-8")
            return
        self.send_response(404)
        self.end_headers()

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args) -> None:
        return


class EnrichBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), FixtureHandler)
        cls.server.daemon_threads = True
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)

    def setUp(self) -> None:
        enrich._ROBOTS_CACHE.clear()
        FixtureHandler.robots_mode = "ok"
        FixtureHandler.hits = []

    def local_config(self, *, robots: bool = True) -> dict:
        cfg = demo_config()
        cfg["privacy"]["allow_private_hosts"] = True
        cfg["privacy"]["allow_social"] = True
        cfg["privacy"]["respect_robots"] = robots
        return cfg

    def local_lead(self, path: str, **overrides) -> dict:
        record = support.make_record(
            title="求推荐独立站 AI 客服",
            snippet="",
            source="web",
        )
        record["url"] = self.base + path
        record.update(overrides)
        return normalize_record(record, demo_config(), now=datetime(2026, 12, 19, 12, tzinfo=timezone.utc))


class UrlSafetyTests(EnrichBase):
    def test_private_loopback_link_local_and_reserved_rejected(self) -> None:
        bad_urls = [
            "http://127.0.0.1/",
            "http://localhost:8765/",
            "http://foo.localhost/",
            "http://service.local/",
            "http://10.0.0.1/",
            "http://192.168.1.1/",
            "http://172.16.0.1/",
            "http://169.254.169.254/latest/meta-data/",
            "http://[::1]/",
            "http://0.0.0.0/",
            "http://100.64.0.1/",
            "file:///etc/passwd",
            "ftp://8.8.8.8/file",
            "https://user:pass@8.8.8.8/",
            "http:///missing-host",
            "not a url",
            "",
        ]
        for url in bad_urls:
            with self.subTest(url=url), self.assertRaises(UnsafeURLError):
                validate_fetch_url(url)

    def test_public_ip_allowed_and_explicit_private_opt_in(self) -> None:
        validate_fetch_url("https://8.8.8.8/path")
        validate_fetch_url("https://[2001:4860:4860::8888]/")
        validate_fetch_url("http://127.0.0.1:8765/test", allow_private=True)
        validate_fetch_url("http://localhost/test", allow_private=True)

    def test_hostname_resolution_rejects_any_private_address(self) -> None:
        public = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]
        mixed = public + [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.8", 443))]
        with mock.patch.object(enrich.socket, "getaddrinfo", return_value=public) as resolver:
            validate_fetch_url("https://example.com/post")
            resolver.assert_called_once()
        with mock.patch.object(enrich.socket, "getaddrinfo", return_value=mixed):
            with self.assertRaises(UnsafeURLError):
                validate_fetch_url("https://example.com/post")
        with mock.patch.object(enrich.socket, "getaddrinfo", side_effect=socket.gaierror("no dns")):
            with self.assertRaises(UnsafeURLError):
                validate_fetch_url("https://missing.invalid/post")

    def test_invalid_hostname_port_rejected(self) -> None:
        with self.assertRaises(UnsafeURLError):
            validate_fetch_url("http://example.com:99999/")

    def test_request_does_not_open_private_targets(self) -> None:
        with mock.patch.object(enrich.urllib.request, "build_opener") as opener:
            result = _request("http://127.0.0.1:8765/api/leads")
        self.assertFalse(result["ok"])
        self.assertEqual(result["status"], 0)
        self.assertIn("禁止", result["error"])
        opener.assert_not_called()

    def test_redirect_to_private_or_non_http_is_blocked(self) -> None:
        handler = _SafeRedirectHandler(allow_private=False)
        req = urllib.request.Request("https://8.8.8.8/start")
        for target in ("http://127.0.0.1/admin", "http://169.254.169.254/latest/meta-data/", "file:///C:/Windows/win.ini", "//localhost/secret"):
            with self.subTest(target=target), self.assertRaises(UnsafeURLError):
                handler.redirect_request(req, None, 302, "Found", {}, target)


class ParsingTests(unittest.TestCase):
    def test_parse_page(self) -> None:
        html = (
            "<html><head><title>示例  页面</title>"
            '<meta name="description" content="一段描述">'
            "<style>.x{color:red}</style><script>alert('bad')</script></head>"
            "<body><h1>你好</h1><p>联系 <a href=\"mailto:sales@acme.cn\">邮箱</a>"
            ' 电话 <a href="tel:+8613800138000">电话</a></p>'
            '<a href="https://t.me/demo_user">TG</a><a href="https://wa.me/8613900139000">WA</a></body></html>'
        )
        page = parse_page(html)
        self.assertEqual(page["title"], "示例 页面")
        self.assertEqual(page["description"], "一段描述")
        self.assertIn("你好", page["text"])
        self.assertIn("提醒" if False else "联系", page["text"])
        self.assertNotIn("alert('bad')", page["text"])
        self.assertNotIn("color:red", page["text"])
        self.assertEqual(page["mailto"], ["sales@acme.cn"])
        self.assertEqual(page["tel"], ["+8613800138000"])
        self.assertIn("https://t.me/demo_user", page["links"])
        self.assertTrue(page["meta"].get("telegram_link"))
        self.assertTrue(page["meta"].get("whatsapp_link"))
        self.assertEqual(parse_page("")["title"], "")
        self.assertLessEqual(len(parse_page("<p>" + "字" * 400_000 + "</p>")["text"]), 300_000)

    def test_decode_body(self) -> None:
        self.assertEqual(_decode_body("中文测试".encode("utf-8"), "text/html; charset=utf-8"), "中文测试")
        self.assertEqual(_decode_body("中文测试".encode("gbk"), "text/html; charset=gbk"), "中文测试")
        self.assertEqual(_decode_body('<meta charset="gbk">中文'.encode("gbk"), "text/html"), '<meta charset="gbk">中文')
        self.assertEqual(_decode_body(b"plain ascii", ""), "plain ascii")
        self.assertIsInstance(_decode_body(b"\xff\xfe\xfa", ""), str)


class RobotsAndEnrichTests(EnrichBase):
    def test_robots_allow_disallow_and_http_errors(self) -> None:
        self.assertEqual(robots_allowed(self.base + "/ok/post", allow_private=True), (True, "robots"))
        self.assertEqual(robots_allowed(self.base + "/private/post", allow_private=True), (False, "robots_disallow"))
        self.assertIn("/robots.txt", FixtureHandler.hits)
        # Result is cached per origin for the same allow_private mode.
        FixtureHandler.hits = []
        self.assertEqual(robots_allowed(self.base + "/ok/post", allow_private=True), (True, "robots"))
        self.assertEqual(FixtureHandler.hits, [])

        enrich._ROBOTS_CACHE.clear()
        FixtureHandler.robots_mode = "404"
        self.assertEqual(robots_allowed(self.base + "/ok/post", allow_private=True), (True, "robots_http_404"))
        enrich._ROBOTS_CACHE.clear()
        FixtureHandler.robots_mode = "500"
        self.assertEqual(robots_allowed(self.base + "/ok/post", allow_private=True), (False, "robots_http_500"))

    def test_robots_fails_closed_for_private_host_or_unreachable(self) -> None:
        self.assertEqual(robots_allowed(self.base + "/ok/post"), (False, "robots_unreachable"))
        self.assertEqual(FixtureHandler.hits, [])
        with mock.patch.object(enrich, "_request", return_value={"ok": False, "status": 0, "error": "网络错误"}):
            enrich._ROBOTS_CACHE.clear()
            self.assertEqual(robots_allowed("https://8.8.8.8/ok"), (False, "robots_unreachable"))

    def test_enrich_one_extracts_public_contacts_and_description(self) -> None:
        cfg = self.local_config()
        lead = self.local_lead("/ok/post")
        info = enrich_one(lead, cfg)
        self.assertEqual(info["status"], "ok")
        self.assertEqual(info["http_status"], 200)
        self.assertTrue(info["final_url"].endswith("/ok/post"))
        self.assertIn("sales@acme.cn", lead["contacts"]["emails"])
        self.assertIn("+8613800138000", lead["contacts"]["phones"])
        self.assertIn("demo_user", lead["contacts"]["telegram"])
        self.assertIn("+8613900139000", lead["contacts"]["whatsapp"])
        self.assertEqual(lead["snippet"], "独立站客服自动化，求推荐工具。")
        self.assertIn("新增", info["note"])
        self.assertEqual(lead["enrichment"]["status"], "ok")
        self.assertIn("/ok/post", FixtureHandler.hits)

    def test_robots_disallow_prevents_page_fetch(self) -> None:
        cfg = self.local_config()
        lead = self.local_lead("/private/post")
        info = enrich_one(lead, cfg)
        self.assertEqual(info["status"], "robots_blocked")
        self.assertEqual(info["note"], "robots_disallow")
        self.assertIn("/robots.txt", FixtureHandler.hits)
        self.assertNotIn("/private/post", FixtureHandler.hits)

    def test_default_config_blocks_local_enrichment(self) -> None:
        cfg = demo_config()
        self.assertFalse(cfg["privacy"]["allow_private_hosts"])
        lead = self.local_lead("/ok/post")
        info = enrich_one(lead, cfg)
        self.assertEqual(info["status"], "robots_blocked")
        self.assertEqual(FixtureHandler.hits, [])

    def test_non_html_and_respect_robots_bypass(self) -> None:
        cfg = self.local_config(robots=False)
        lead = self.local_lead("/ok/json")
        info = enrich_one(lead, cfg)
        self.assertEqual(info["status"], "unsupported")
        self.assertIn("application/json", info["note"])
        self.assertEqual(lead["contacts"]["emails"], [])
        self.assertNotIn("/robots.txt", FixtureHandler.hits)

        cfg = self.local_config(robots=True)
        enrich._ROBOTS_CACHE.clear()
        lead_ok = self.local_lead("/ok/post")
        cfg["privacy"]["respect_robots"] = False
        self.assertEqual(enrich_one(lead_ok, cfg)["status"], "ok")
        self.assertNotIn("/robots.txt", FixtureHandler.hits)

    def test_enrich_leads_returns_bounded_results(self) -> None:
        cfg = self.local_config()
        leads = [self.local_lead("/ok/post"), self.local_lead("/ok/post", url=self.base + "/private/post")]
        results = enrich_leads(leads, cfg, ids=[leads[1]["id"]], limit=1, force=True, delay=0)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["id"], leads[1]["id"])
        self.assertEqual(results[0]["status"], "robots_blocked")


class TargetSelectionTests(unittest.TestCase):
    def test_selection_filters_and_force(self) -> None:
        now = datetime(2026, 12, 19, 12, tzinfo=timezone.utc)
        cfg = demo_config()

        def lead(n: int, **overrides) -> dict:
            item = normalize_record(
                support.make_record(title=f"求推荐 AI 客服 {n}", url=f"https://example.org/post/{n}", source="web"),
                cfg,
                now=now,
            )
            item.update(overrides)
            return item

        fresh = lead(1)
        contacted = lead(2, contacts={"emails": ["sales@acme.cn"], "phones": [], "wechat": [], "telegram": [], "whatsapp": []})
        rejected = lead(3, review={"verdict": "reject"})
        ignored = lead(4, status="ignored")
        old_attempt = lead(5, enrichment={"attempted_at": (now - timedelta(days=10)).isoformat().replace("+00:00", "Z")})
        too_soon = lead(6, enrichment={"attempted_at": (now - timedelta(days=1)).isoformat().replace("+00:00", "Z")})
        no_url = lead(7, url="")
        for item in (fresh, contacted, rejected, ignored, old_attempt, too_soon, no_url):
            item["score"] = 10
        selected = select_enrichment_targets([fresh, contacted, rejected, ignored, old_attempt, too_soon, no_url], limit=10, now=now)
        self.assertEqual({x["id"] for x in selected}, {fresh["id"], old_attempt["id"]})
        forced = select_enrichment_targets([fresh, contacted, too_soon, rejected, ignored], limit=10, force=True, now=now)
        self.assertEqual({x["id"] for x in forced}, {fresh["id"], contacted["id"], too_soon["id"]})
        explicit = select_enrichment_targets([fresh, contacted, rejected], ids=[rejected["id"]], limit=0, now=now)
        self.assertEqual([x["id"] for x in explicit], [rejected["id"]])
        self.assertEqual(select_enrichment_targets([fresh], limit=0, now=now), [])

    def test_selection_orders_by_score_and_respects_limit(self) -> None:
        now = datetime(2026, 12, 19, 12, tzinfo=timezone.utc)
        cfg = demo_config()
        items = []
        for n, score in enumerate((10, 90, 50)):
            item = normalize_record(support.make_record(url=f"https://example.org/p/{n}"), cfg, now=now)
            item["score"] = score
            items.append(item)
        selected = select_enrichment_targets(items, limit=2, now=now)
        self.assertEqual([x["score"] for x in selected], [90, 50])


if __name__ == "__main__":
    unittest.main()
