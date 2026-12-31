"""Local read/write dashboard server for Demand Radar."""
from __future__ import annotations

import json
import threading
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from .config import ConfigError, load_config
from .leads import find_lead, lead_public_dict, lead_stats, update_lead_fields
from .reports import render_dashboard
from .utils import now_iso


class _Handler(BaseHTTPRequestHandler):
    server_version = "DemandRadar/1.0"

    # -- helpers -------------------------------------------------------
    @property
    def workspace(self):
        return self.server.workspace

    def _config(self) -> dict[str, Any]:
        try:
            return load_config(self.workspace.home, required=True)
        except ConfigError:
            return self.server.config

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, payload: Any) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8")

    def _origin_ok(self) -> bool:
        origin = self.headers.get("Origin")
        if not origin:
            return True
        try:
            parsed = urllib.parse.urlsplit(origin)
        except ValueError:
            return False
        host = self.headers.get("Host", "")
        return parsed.hostname in {"127.0.0.1", "localhost", "::1"} and (
            not host or parsed.netloc == host
        )

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        # Silence per-request logs unless debugging is requested.
        import os

        if os.environ.get("DEMANDRADAR_DEBUG"):
            super().log_message(format, *args)

    # -- routes --------------------------------------------------------
    def do_GET(self) -> None:  # noqa: N802
        path = urllib.parse.urlsplit(self.path).path
        if path in {"/", "/index.html", "/dashboard"}:
            config = self._config()
            data = self.workspace.load_leads()
            history = self.workspace.load_history()
            stats = lead_stats(data.get("leads") or [], history=history)
            generated = now_iso()
            html = render_dashboard(data.get("leads") or [], config, stats, generated_at=generated, serve=True)
            self._send(200, html.encode("utf-8"), "text/html; charset=utf-8")
            return
        if path == "/api/leads":
            data = self.workspace.load_leads()
            history = self.workspace.load_history()
            leads = [lead_public_dict(lead) for lead in (data.get("leads") or [])]
            self._json(200, {
                "generated_at": now_iso(),
                "leads": leads,
                "stats": lead_stats(data.get("leads") or [], history=history),
            })
            return
        if path == "/api/stats":
            data = self.workspace.load_leads()
            history = self.workspace.load_history()
            self._json(200, lead_stats(data.get("leads") or [], history=history))
            return
        if path == "/health":
            self._json(200, {"ok": True, "service": "demand-radar", "generated_at": now_iso()})
            return
        self._json(404, {"ok": False, "error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        path = urllib.parse.urlsplit(self.path).path
        if path != "/api/update":
            self._json(404, {"ok": False, "error": "not found"})
            return
        if not self._origin_ok():
            self._json(403, {"ok": False, "error": "origin not allowed"})
            return
        if not (self.headers.get("Content-Type") or "").lower().startswith("application/json"):
            self._json(415, {"ok": False, "error": "Content-Type must be application/json"})
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length <= 0 or length > 1_000_000:
            self._json(400, {"ok": False, "error": "invalid body length"})
            return
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._json(400, {"ok": False, "error": "invalid json"})
            return
        if not isinstance(payload, dict) or not payload.get("id"):
            self._json(400, {"ok": False, "error": "id is required"})
            return
        if "status" not in payload and "notes" not in payload:
            self._json(400, {"ok": False, "error": "nothing to update"})
            return
        try:
            with self.server.write_lock:
                config = self._config()
                data = self.workspace.load_leads()
                lead = find_lead(data.get("leads") or [], str(payload["id"]))
                if lead is None:
                    self._json(404, {"ok": False, "error": "lead not found"})
                    return
                update_lead_fields(
                    lead,
                    config,
                    status=payload.get("status") if "status" in payload else None,
                    notes=payload.get("notes") if "notes" in payload else None,
                )
                self.workspace.save_leads(data)
                self._json(200, {"ok": True, "lead": lead_public_dict(lead)})
        except ValueError as exc:
            self._json(400, {"ok": False, "error": str(exc)})
        except Exception as exc:  # pragma: no cover - defensive server boundary
            self._json(500, {"ok": False, "error": f"update failed: {exc}"})


def make_server(workspace, config: dict[str, Any], host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    httpd = ThreadingHTTPServer((host, int(port)), _Handler)
    httpd.daemon_threads = True
    httpd.workspace = workspace
    httpd.config = config
    httpd.write_lock = threading.Lock()
    return httpd


def run_server(
    workspace,
    config: dict[str, Any],
    host: str = "127.0.0.1",
    port: int = 8765,
    *,
    open_browser: bool = False,
) -> None:
    httpd = make_server(workspace, config, host=host, port=port)
    actual_host, actual_port = httpd.server_address[:2]
    url = f"http://{actual_host}:{actual_port}"
    print(f"需求雷达看板已启动：{url}")
    print("数据目录：" + str(workspace.home))
    print("按 Ctrl+C 停止；停止后看板不可访问。")
    if open_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。")
    finally:
        httpd.server_close()
