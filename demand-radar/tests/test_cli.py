from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import support
from demandradar.store import Workspace
from demandradar.utils import query_id


class CliWorkflowTests(support.WorkspaceCase, unittest.TestCase):
    def test_end_to_end_sales_workflow(self) -> None:
        # 1. Configuration validation and creation.
        code, out, err = support.invoke(["init", "--home", self.home, "--json"])
        self.assertEqual(code, 2)
        self.assertIn("缺少必填参数", err)
        code, out, err = support.invoke(
            [
                "init", "--home", self.home,
                "--product-name", "AI 客服机器人",
                "--product-desc", "面向跨境电商独立站的 AI 客服，自动回复售前售后问题。",
                "--value-prop", "7x24 小时自动接待，减少重复回复。",
                "--customer-profile", "跨境电商独立站卖家、DTC 品牌",
                "--regions", "中国大陆,东南亚",
                "--languages", "zh,en",
                "--keywords", "AI 客服,客服机器人,客服自动化,AI customer support",
                "--pain-points", "客服回复慢,夜间没人回消息,人工客服成本高",
                "--competitors", "Zendesk,Gorgias",
                "--industry-keywords", "跨境电商,独立站,DTC,Shopify",
                "--exclude-keywords", "培训课程,招聘信息",
                "--channels", "知乎,reddit,web",
                "--sender-name", "Lin",
                "--sender-role", "客户成功顾问",
                "--json",
            ]
        )
        self.assertEqual(code, 0, err)
        created = support.parse_json(out)
        self.assertTrue(Path(created["config_path"]).exists())
        self.assertEqual(created["config"]["channels"], ["zhihu", "reddit", "web"])
        ws = Workspace(self.home)
        self.assertTrue(ws.config_exists())

        # 2. Query planning persists the plan and registers history.
        code, out, err = support.invoke(["plan", "--home", self.home, "--limit", "4", "--json"])
        self.assertEqual(code, 0, err)
        plan = support.parse_json(out)
        self.assertEqual(plan["selected_count"], 4)
        self.assertEqual(len(plan["queries"]), 4)
        history = ws.load_history()
        self.assertEqual(len(history["queries"]), 4)
        for query in plan["queries"]:
            self.assertEqual(history["queries"][query["id"]]["plan_count"], 1)
            self.assertEqual(history["queries"][query["id"]]["last_run_at"], "")
        self.assertEqual(ws.load_plan()["selected_count"], 4)

        # 3. Import one good JSON array containing a bad row: errors are isolated.
        first_query = plan["queries"][0]
        second_query = next((q for q in plan["queries"][1:] if q["id"] != first_query["id"]), plan["queries"][1])
        lead1_record = support.make_record(
            query=first_query["query"],
            query_id=first_query["id"],
            email="sales@acme.cn",
        )
        bad_record = {
            "title": "无效链接",
            "url": "javascript:alert(1)",
            "query": "无效查询不应标记",
            "query_id": query_id("无效查询不应标记"),
        }
        lead2_record = support.make_record(
            title="Looking for an AI customer support tool (Gorgias alternative)",
            url="https://www.reddit.com/r/shopify/comments/abc123/looking_for_ai_support/",
            snippet="We run a small DTC store and Gorgias is getting expensive. Looking for an AI customer support tool that handles after-hours chats. Budget around $100/mo.",
            author="shopify_founder",
            published_at="2026-12-17T10:00:00Z",
            source="reddit",
            query=second_query["query"],
            query_id=second_query["id"],
        )
        import_path = Path(self._tmp.name) / "import.json"
        import_path.write_text(json.dumps([lead1_record, bad_record, lead2_record], ensure_ascii=False), encoding="utf-8-sig")
        code, out, err = support.invoke(["import", "--home", self.home, "--file", str(import_path), "--json"])
        self.assertEqual(code, 0, err)
        imported = support.parse_json(out)
        self.assertEqual((imported["records"], imported["added"], imported["updated"], imported["error_count"]), (3, 2, 0, 1))
        self.assertEqual(imported["errors"][0]["index"], 1)
        self.assertIn("http/https", imported["errors"][0]["error"])
        ids = [item["id"] for item in imported["items"]]
        lead1_id, lead2_id = ids
        history = ws.load_history()
        self.assertTrue(history["queries"][first_query["id"]]["last_run_at"])
        self.assertTrue(history["queries"][second_query["id"]]["last_run_at"])
        self.assertNotIn(query_id("无效查询不应标记"), history["queries"])

        # 4. List / filter / show.
        code, out, err = support.invoke(["list", "--home", self.home, "--json", "--limit", "1"])
        self.assertEqual(code, 0, err)
        listed = support.parse_json(out)
        self.assertEqual((listed["total"], listed["shown"]), (2, 1))
        self.assertEqual(len(listed["leads"]), 1)
        code, out, err = support.invoke(["show", "--home", self.home, "--id", lead1_id, "--json"])
        self.assertEqual(code, 0, err)
        shown = support.parse_json(out)
        self.assertEqual(shown["source"], "zhihu")
        self.assertIn("sales@acme.cn", shown["contacts"]["emails"])
        self.assertGreaterEqual(shown["score"], 70)
        code, out, err = support.invoke(["show", "--home", self.home, "--id", "ld_missing", "--json"])
        self.assertEqual(code, 2)
        self.assertIn("找不到线索", err)
        code, out, err = support.invoke(["list", "--home", self.home, "--source", "reddit", "--json"])
        self.assertEqual([lead["id"] for lead in support.parse_json(out)["leads"]], [lead2_id])
        code, out, err = support.invoke(["list", "--home", self.home, "--json"])
        self.assertNotIn("无效链接", out)

        # 5. Review bundle and semantic annotations.
        code, out, err = support.invoke(["review", "--home", self.home, "--json"])
        self.assertEqual(code, 0, err)
        bundle = support.parse_json(out)
        self.assertEqual(bundle["count"], 2)
        self.assertTrue(bundle["review_guide"])
        review_item = next(item for item in bundle["leads"] if item["id"] == lead1_id)
        self.assertIn("求推荐", review_item["title"])
        self.assertIn("独立站", review_item["snippet"])
        self.assertEqual(review_item["current_review"]["verdict"], "unreviewed")
        code, out, err = support.invoke([
            "annotate", "--home", self.home, "--id", lead1_id, "--verdict", "qualified", "--urgency", "high",
            "--reason", "明确求推荐，夜间场景与预算清楚。", "--reply", "你好小陈，方便说下每天夜间咨询量吗？", "--json",
        ])
        self.assertEqual(code, 0, err)
        annotated = support.parse_json(out)
        self.assertEqual(annotated["review"]["verdict"], "qualified")
        self.assertEqual(annotated["review"]["urgency"], "high")
        self.assertEqual(annotated["status"], "new")
        code, out, err = support.invoke([
            "annotate", "--home", self.home, "--id", lead2_id, "--verdict", "maybe", "--urgency", "medium",
            "--reason", "明确在找替代品，但还需确认是否接受 AI 方案。", "--json",
        ])
        self.assertEqual(code, 0, err)
        code, out, err = support.invoke(["review", "--home", self.home, "--json"])
        self.assertEqual(support.parse_json(out)["count"], 0)
        code, out, err = support.invoke(["review", "--home", self.home, "--json", "--include-reviewed"])
        self.assertEqual(support.parse_json(out)["count"], 2)
        code, out, err = support.invoke(["annotate", "--home", self.home, "--id", lead1_id, "--verdict", "bad", "--reason", "x"])
        self.assertEqual(code, 2)  # argparse rejects invalid choices
        self.assertIn("invalid choice", err)

        # 6. Drafts, contacts, rescoring and pipeline update.
        code, out, err = support.invoke(["draft", "--home", self.home, "--id", lead1_id, "--json"])
        self.assertEqual(code, 0, err)
        drafted = support.parse_json(out)
        self.assertEqual(drafted["generated"], 1)
        self.assertTrue(drafted["items"][0]["draft"])
        self.assertEqual(drafted["items"][0]["language"], "zh")
        code, out, err = support.invoke(["draft", "--home", self.home, "--id", "ld_missing", "--json"])
        self.assertEqual(code, 2)
        self.assertIn("找不到线索", err)
        code, out, err = support.invoke([
            "contact", "--home", self.home, "--id", lead1_id, "--email", "Support@Acme.cn", "--phone", "13800138000", "--wechat", "acme_cs", "--json",
        ])
        self.assertEqual(code, 0, err)
        contact = support.parse_json(out)
        self.assertIn("support@acme.cn", contact["contacts"]["emails"])
        self.assertIn("+8613800138000", contact["contacts"]["phones"])
        self.assertIn("acme_cs", contact["contacts"]["wechat"])
        code, out, err = support.invoke(["score", "--home", self.home, "--id", lead1_id, "--json"])
        self.assertEqual(code, 0, err)
        rescored = support.parse_json(out)
        self.assertEqual(rescored["rescored"], 1)
        self.assertIn("A", rescored["by_grade"])
        code, out, err = support.invoke([
            "update", "--home", self.home, "--id", lead1_id, "--status", "contacted", "--append-note", "已在原帖下公开回复", "--json",
        ])
        self.assertEqual(code, 0, err)
        self.assertEqual(support.parse_json(out)["status"], "contacted")
        code, out, err = support.invoke(["update", "--home", self.home, "--id", lead1_id, "--append-note", "等待对方回复", "--json"])
        self.assertEqual(code, 0, err)
        self.assertEqual(support.parse_json(out)["notes"], "已在原帖下公开回复\n等待对方回复")
        code, out, err = support.invoke(["draft", "--home", self.home, "--json", "--top", "10"])
        self.assertEqual(code, 0, err)
        self.assertEqual(support.parse_json(out)["generated"], 2)

        # 7. Stats and query history.
        code, out, err = support.invoke(["stats", "--home", self.home, "--json"])
        self.assertEqual(code, 0, err)
        stats = support.parse_json(out)
        self.assertEqual(stats["total"], 2)
        self.assertEqual(stats["by_status"]["contacted"], 1)
        self.assertEqual(stats["by_verdict"]["qualified"], 1)
        self.assertEqual(stats["with_contacts"], 1)
        self.assertEqual(stats["queries"], {"planned": 4, "done": 2})
        code, out, err = support.invoke(["mark-query", "--home", self.home, "--query", "临时手动查询", "--results", "0", "--json"])
        self.assertEqual(code, 0, err)
        self.assertEqual(support.parse_json(out)["results"], 0)
        self.assertEqual(ws.load_history()["queries"][query_id("临时手动查询")]["results"], 0)
        code, out, err = support.invoke(["mark-query", "--home", self.home])
        self.assertEqual(code, 2)
        self.assertIn("query-id", err)

        # 8. Exports and reports.
        export_dir = Path(self._tmp.name) / "exports"
        code, out, err = support.invoke(["export", "--home", self.home, "--format", "csv", "--output", str(export_dir / "leads.csv"), "--json"])
        self.assertEqual(code, 0, err)
        exported = support.parse_json(out)
        self.assertEqual((exported["format"], exported["count"]), ("csv", 2))
        self.assertTrue((export_dir / "leads.csv").exists())
        code, out, err = support.invoke(["export", "--home", self.home, "--format", "json", "--min-score", "70", "--output", str(export_dir / "leads.json"), "--json"])
        self.assertEqual(code, 0, err)
        high_score = support.parse_json((export_dir / "leads.json").read_text(encoding="utf-8"))
        self.assertTrue(all(lead["score"] >= 70 for lead in high_score))
        code, out, err = support.invoke(["export", "--home", self.home, "--format", "xlsx", "--output", str(export_dir / "leads.xlsx"), "--json"])
        self.assertEqual(code, 0, err)
        self.assertTrue(zipfile.is_zipfile(export_dir / "leads.xlsx"))
        code, out, err = support.invoke(["report", "--home", self.home, "--format", "both", "--json"])
        self.assertEqual(code, 0, err)
        report = support.parse_json(out)
        self.assertEqual(report["count"], 2)
        for key in ("markdown", "html", "latest_markdown", "latest_html"):
            self.assertTrue(Path(report["files"][key]).exists(), key)
        markdown = Path(report["files"]["latest_markdown"]).read_text(encoding="utf-8")
        html = Path(report["files"]["latest_html"]).read_text(encoding="utf-8")
        self.assertIn("你好小陈", markdown)
        self.assertIn("AI 客服机器人", html)
        self.assertIn("window.__DR_SERVED__ = false;", html)

    def test_human_output_and_demo(self) -> None:
        self.init_demo_workspace()
        code, out, err = support.invoke(["plan", "--home", self.home, "--limit", "3"])
        self.assertEqual(code, 0, err)
        self.assertIn("搜索计划已生成", out)
        self.assertIn("demand", out)
        code, out, err = support.invoke(["demo", "--home", self.home, "--force", "--json"])
        self.assertEqual(code, 0, err)
        info = support.parse_json(out)
        self.assertTrue(info["demo"])
        self.assertEqual((info["records"], info["added"], info["errors"]), (14, 14, 0))
        self.assertEqual(info["stats"]["total"], 14)
        demo_sources = {lead["source"] for lead in Workspace(self.home).load_leads()["leads"]}
        self.assertTrue({"douyin", "kuaishou"}.issubset(demo_sources))
        for key in ("markdown", "html", "csv"):
            self.assertTrue(Path(info[key]).exists(), key)
        code, out, err = support.invoke(["demo", "--home", self.home, "--json"])
        self.assertEqual(code, 2)
        self.assertIn("--force", err)
        code, out, err = support.invoke(["stats", "--home", self.home])
        self.assertEqual(code, 0, err)
        self.assertIn("总线索：14", out)
        self.assertIn("评级：A", out)
        code, out, err = support.invoke(["show", "--home", self.home, "--id", "ld_missing"])
        self.assertEqual(code, 2)

    def test_stdin_import_handles_utf8_bytes(self) -> None:
        self.init_demo_workspace()
        entry = str(support.SCRIPTS / "demandradar.py")
        payload = json.dumps([support.make_record(query="求推荐 AI 客服")], ensure_ascii=False).encode("utf-8")
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        result = subprocess.run(
            [sys.executable, entry, "import", "--home", self.home, "--stdin", "--json"],
            input=payload,
            capture_output=True,
            cwd=str(support.ROOT),
            env=env,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
        data = json.loads(result.stdout.decode("utf-8"))
        self.assertEqual(data["added"], 1)
        self.assertEqual(data["error_count"], 0)
        self.assertIn("求推荐", data["items"][0]["title"])
        history = Workspace(self.home).load_history()
        self.assertTrue(history["queries"][query_id("求推荐 AI 客服")]["last_run_at"])

    def test_help_and_subcommand_help(self) -> None:
        entry = str(support.SCRIPTS / "demandradar.py")
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        for args in (["--help"], ["plan", "--help"], ["--version"]):
            with self.subTest(args=args):
                result = subprocess.run([sys.executable, entry, *args], capture_output=True, cwd=str(support.ROOT), env=env, timeout=30)
                self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
                text = result.stdout.decode("utf-8")
                self.assertTrue("demandradar" in text or "demand-radar" in text)
        result = subprocess.run([sys.executable, entry, "--help"], capture_output=True, cwd=str(support.ROOT), env=env, timeout=30)
        help_text = result.stdout.decode("utf-8")
        for command in ("init", "plan", "import", "review", "annotate", "contact", "update", "report", "serve", "demo"):
            self.assertIn(command, help_text)


if __name__ == "__main__":
    unittest.main()
