from __future__ import annotations

import csv
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import support
from demandradar import constants as C
from demandradar.config import demo_config
from demandradar.leads import annotate_lead, lead_public_dict, lead_stats
from demandradar.reports import (
    CSV_COLUMNS,
    ReportError,
    csv_row,
    export_csv,
    export_json,
    export_leads,
    export_xlsx,
    render_dashboard,
    render_markdown,
)


class ReportTests(unittest.TestCase):
    def setUp(self) -> None:
        self.cfg = demo_config()
        self.lead = support.make_lead(email="sales@acme.cn")
        annotate_lead(
            self.lead,
            self.cfg,
            verdict="qualified",
            urgency="high",
            reason="明确求推荐，预算和场景清楚。",
            reply="你好小陈，看到你在找独立站 AI 客服。方便说下每天夜间咨询量吗？",
            reviewer="tester",
        )
        self.stats = lead_stats([self.lead], history={"queries": {"q1": {"last_run_at": "x"}}})

    def test_markdown_report(self) -> None:
        text = render_markdown([self.lead], self.cfg, self.stats, generated_at="2026-12-19T12:00:00Z", limit=20)
        self.assertIn("# 需求雷达 · 全网获客报告", text)
        self.assertIn("- 产品/服务：AI 客服机器人", text)
        self.assertIn("- 生成时间：2026-12-19 20:00（Asia/Shanghai）", text)
        self.assertIn("搜索查询：已完成 1 / 计划 1", text)
        self.assertIn("## 优先跟进", text)
        self.assertIn("语义复核：确认有效（紧急度：高）", text)
        self.assertIn("> 你好小陈", text)
        self.assertIn("<https://zhihu.com/question/123456>", text)
        self.assertIn("发送前请人工核对", text)

    def test_markdown_empty_and_limit(self) -> None:
        empty = render_markdown([], self.cfg, lead_stats([]), generated_at="2026-12-19T12:00:00Z")
        self.assertIn("## 暂无线索", empty)
        one = render_markdown([self.lead], self.cfg, self.stats, limit=0)
        self.assertIn("前 0 条", one)
        self.assertNotIn("### 1.", one)

    def test_dashboard_placeholders_and_script_safety(self) -> None:
        evil = support.make_lead(
            url="https://example.org/post",
            title="正常标题",
            snippet="正常摘要",
            source="web",
        )
        # Simulate hostile stored data (e.g. a hand-edited workspace or a future
        # importer that bypassed the cleaning layer).
        evil["title"] = '</script><script>window.__pwned=true</script>'
        evil["snippet"] = '<img src=x onerror="alert(1)">'
        evil["notes"] = "'; DROP TABLE leads; --"
        leads = [self.lead, evil]
        stats = lead_stats(leads)
        html = render_dashboard(leads, self.cfg, stats, generated_at="2026-12-19T12:00:00Z", serve=False)
        for marker in ("__PRODUCT_NAME_HTML__", "__TARGET_PROFILE_HTML__", "__GENERATED_AT__", "__DR_DATA_JSON__", "__SERVE_MODE__", "__STATIC_STATS_HTML__", "__STATIC_LEADS_HTML__"):
            self.assertNotIn(marker, html)
        self.assertIn("AI 客服机器人", html)
        self.assertIn("window.__DR_SERVED__ = false;", html)
        self.assertNotIn("</script><script>window.__pwned", html)
        self.assertIn("\\u003c/script\\u003e\\u003cscript\\u003ewindow.__pwned", html)
        self.assertIn("\\u003cimg src=x onerror=", html)
        self.assertNotIn('<img src=x onerror="alert(1)">', html)
        # The initial HTML contains readable cards before any JavaScript runs.
        # These are escaped too, so hostile stored values cannot become markup.
        self.assertIn("求推荐适合独立站的 AI 客服", html)
        self.assertIn("&lt;img src=x onerror=&quot;alert(1)&quot;&gt;", html)
        self.assertNotIn("<img src=x onerror=", html)
        # Extract the embedded data object and prove it still decodes exactly.
        prefix = "window.__DR_DATA__ = "
        start = html.index(prefix) + len(prefix)
        end = html.index(";\n", start)
        data = json.loads(html[start:end])
        self.assertEqual(data["leads"][1]["title"], evil["title"])
        self.assertEqual(data["leads"][0]["score"], self.lead["score"])
        self.assertEqual(data["config"]["product"]["name"], "AI 客服机器人")
        dashboard_channels = {item["id"]: item for item in data["config"]["channels"]}
        self.assertEqual(set(dashboard_channels), set(C.CHANNELS))
        self.assertEqual(dashboard_channels["douyin"]["label"], "抖音")
        self.assertEqual(dashboard_channels["kuaishou"]["label"], "快手")
        self.assertEqual(dashboard_channels["kuaishou"]["modes"], ["demand"])
        self.assertEqual(len(data["leads"]), 2)
        served = render_dashboard(leads, self.cfg, stats, serve=True)
        self.assertIn("window.__DR_SERVED__ = true;", served)

    def test_dashboard_contains_responsive_accessibility_and_export_hooks(self) -> None:
        html = render_dashboard([self.lead], self.cfg, self.stats)
        for token in ('lang="zh-CN"', "name=\"viewport\"", 'aria-label="筛选线索"', 'id="leadList"', "refreshData", "exportFilteredCsv", "[hidden] { display: none !important; }", 'id="coverageSection"', 'id="coverageList"', "function renderCoverage()", "function enabledChannels()", "data-channel", "channel-pill"):
            self.assertIn(token, html)
        self.assertNotIn("undefined", html)

    def test_csv_injection_and_roundtrip(self) -> None:
        evil = support.make_lead(url="https://example.org/formula", title="=1+1", snippet="普通内容", source="web")
        self.assertEqual(csv_row(evil)["title"], "'=1+1")
        self.assertEqual(csv_row(evil)["url"], "https://example.org/formula")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "export.csv"
            count = export_csv([self.lead, evil], path)
            self.assertEqual(count, 2)
            raw = path.read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
            with path.open("r", encoding="utf-8-sig", newline="") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 2)
            self.assertEqual(list(rows[0]), [label for _, label in CSV_COLUMNS])
            self.assertEqual(rows[0]["邮箱"], "sales@acme.cn")
            self.assertEqual(rows[0]["复核结论"], "确认有效")
            self.assertEqual(rows[0]["建议回复"], self.lead["review"]["reply"])
            self.assertEqual(rows[1]["标题/公司"], "'=1+1")

    def test_json_export_contains_public_fields(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "export.json"
            self.assertEqual(export_json([self.lead], path), 1)
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(data, [lead_public_dict(self.lead)])
            self.assertNotIn("url_raw", data[0])

    def test_xlsx_is_valid_zero_dependency_workbook(self) -> None:
        control = support.make_lead(url="https://example.org/control", title="含控制字符\x01标题", source="web")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "export.xlsx"
            self.assertEqual(export_xlsx([self.lead, control], path), 2)
            with zipfile.ZipFile(path) as archive:
                names = set(archive.namelist())
                for required in ("[Content_Types].xml", "_rels/.rels", "xl/workbook.xml", "xl/_rels/workbook.xml.rels", "xl/styles.xml", "xl/worksheets/sheet1.xml"):
                    self.assertIn(required, names)
                    ElementTree.fromstring(archive.read(required))
                sheet = ElementTree.fromstring(archive.read("xl/worksheets/sheet1.xml"))
            ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
            rows = sheet.findall(".//m:sheetData/m:row", ns)
            self.assertEqual(len(rows), 3)
            self.assertEqual(sheet.find("m:dimension", ns).attrib["ref"], "A1:AE3")
            self.assertEqual(sheet.find("m:autoFilter", ns).attrib["ref"], "A1:AE3")
            header = ["".join(cell.itertext()) for cell in rows[0].findall("m:c/m:is/m:t", ns)]
            self.assertEqual(header[:7], ["ID", "标题/公司", "链接", "类型", "渠道ID", "渠道", "作者/联系人"])
            self.assertEqual("".join(rows[2].findall("m:c/m:is/m:t", ns)[1].itertext()), "含控制字符标题")
            self.assertNotIn(b"<f>", zipfile.ZipFile(path).read("xl/worksheets/sheet1.xml"))
            try:
                from openpyxl import load_workbook
            except ImportError:
                load_workbook = None
            if load_workbook is not None:
                wb = load_workbook(path)
                ws = wb.active
                self.assertEqual(ws.title, "线索")
                self.assertEqual(ws.max_row, 3)
                self.assertEqual(ws.max_column, len(CSV_COLUMNS))
                self.assertEqual(ws.freeze_panes, "A2")
                self.assertEqual(ws["B2"].value, self.lead["title"])
                self.assertEqual(ws["A2"].value, self.lead["id"])

    def test_export_leads_dispatch_and_errors(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            self.assertEqual(export_leads([self.lead], base / "a.CSV", "CSV"), 1)
            self.assertEqual(export_leads([self.lead], base / "a.json", "json"), 1)
            self.assertEqual(export_leads([self.lead], base / "a.xlsx", "excel"), 1)
            with self.assertRaises(ReportError):
                export_leads([], base / "a.txt", "txt")
            with self.assertRaises(ReportError):
                export_leads([], base / "a.md", "md")


if __name__ == "__main__":
    unittest.main()
