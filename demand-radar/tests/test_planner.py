from __future__ import annotations

import unittest

import support
from demandradar import constants as C
from demandradar.config import build_config_from_values, demo_config, normalize_config
from demandradar.planner import (
    PlannerError,
    available_channels,
    build_plan,
    channel_site_clause,
    find_query_id,
    generate_candidates,
    history_stats,
    mark_done_for_record,
    mark_query_done,
    mentions_region,
    normalize_channel_list,
    register_plan,
    select_diverse,
    validate_mode,
)


class PlannerTests(unittest.TestCase):
    def test_channel_selection_respects_language_and_mode(self) -> None:
        cfg = demo_config()
        demand = available_channels(cfg, "demand")
        self.assertIn("web", demand)
        self.assertIn("zhihu", demand)
        self.assertIn("douyin", demand)
        self.assertIn("kuaishou", demand)
        self.assertIn("reddit", demand)
        self.assertNotIn("cn_directories", demand)
        company = available_channels(cfg, "company")
        self.assertIn("cn_directories", company)
        self.assertIn("global_directories", company)
        self.assertNotIn("zhihu", company)
        cfg["target"]["languages"] = ["zh"]
        zh_only = available_channels(cfg, "demand")
        self.assertIn("zhihu", zh_only)
        self.assertIn("douyin", zh_only)
        self.assertIn("kuaishou", zh_only)
        self.assertNotIn("reddit", zh_only)
        self.assertNotIn("quora", zh_only)
        cfg["target"]["languages"] = ["zh", "en"]
        cfg["channels"] = ["reddit"]
        self.assertEqual(available_channels(cfg, "demand"), ["reddit"])
        self.assertEqual(available_channels(cfg, "company"), [])

    def test_site_clause(self) -> None:
        self.assertEqual(channel_site_clause("zhihu"), "site:zhihu.com")
        self.assertEqual(channel_site_clause("douyin"), "site:douyin.com")
        self.assertEqual(channel_site_clause("kuaishou"), "(site:kuaishou.com OR site:gifshow.com)")
        self.assertEqual(channel_site_clause("x"), "(site:x.com OR site:twitter.com)")
        self.assertEqual(channel_site_clause("web"), "")
        self.assertEqual(channel_site_clause("missing"), "")

    def test_generate_candidates_content(self) -> None:
        candidates = generate_candidates(demo_config(), "demand")
        self.assertGreater(len(candidates), 24)
        ids = [c["id"] for c in candidates]
        self.assertEqual(len(ids), len(set(ids)))
        zhihu = [c for c in candidates if c["channel"] == "zhihu"]
        self.assertTrue(zhihu)
        self.assertTrue(all("site:zhihu.com" in c["query"] for c in zhihu))
        self.assertTrue(all(c["language"] == "zh" for c in zhihu))
        douyin = [c for c in candidates if c["channel"] == "douyin"]
        self.assertTrue(douyin)
        self.assertTrue(all("site:douyin.com" in c["query"] and c["language"] == "zh" for c in douyin))
        kuaishou = [c for c in candidates if c["channel"] == "kuaishou"]
        self.assertTrue(kuaishou)
        self.assertTrue(all("(site:kuaishou.com OR site:gifshow.com)" in c["query"] and c["language"] == "zh" for c in kuaishou))
        reddit = [c for c in candidates if c["channel"] == "reddit"]
        self.assertTrue(all(c["language"] == "en" for c in reddit))
        self.assertTrue(all("site:reddit.com" in c["query"] for c in reddit))
        self.assertTrue(all(c["angle"] != "custom" for c in candidates))

    def test_generate_candidates_filtering(self) -> None:
        cfg = demo_config()
        only = generate_candidates(cfg, "demand", channels=["zhihu"], angles=["recommend"])
        self.assertTrue(only)
        self.assertTrue(all(c["channel"] == "zhihu" and c["angle"] == "recommend" for c in only))
        with self.assertRaises(PlannerError):
            generate_candidates(cfg, "demand", channels=["nonexistent"])
        with self.assertRaises(PlannerError):
            generate_candidates(cfg, "demand", angles=["nonexistent"])
        with self.assertRaises(PlannerError):
            generate_candidates(cfg, "unknown")

    def test_missing_angle_terms_skipped(self) -> None:
        cfg = demo_config()
        cfg["target"]["competitors"] = []
        candidates = generate_candidates(cfg, "demand", channels=["zhihu"])
        self.assertFalse(any(c["angle"] == "alternative" for c in candidates))
        cfg["target"]["pain_points"] = []
        candidates = generate_candidates(cfg, "demand", channels=["zhihu"])
        self.assertFalse(any(c["angle"] == "problem" for c in candidates))

    def test_local_templates_need_region(self) -> None:
        cfg = demo_config()
        cfg["target"]["regions"] = []
        with self.assertRaises(PlannerError):
            generate_candidates(cfg, "demand", channels=["zhihu"], angles=["local"])
        cfg["target"]["regions"] = ["深圳", "上海"]
        local = generate_candidates(cfg, "demand", channels=["zhihu"], angles=["local"])
        self.assertTrue(any("深圳" in c["query"] for c in local))
        self.assertTrue(any("上海" in c["query"] for c in local))

    def test_company_mode_candidates(self) -> None:
        candidates = generate_candidates(demo_config(), "company")
        self.assertTrue(candidates)
        channels = {c["channel"] for c in candidates}
        self.assertIn("cn_directories", channels)
        self.assertIn("global_directories", channels)
        self.assertTrue(all(c["mode"] == "company" for c in candidates))
        self.assertTrue(any("招聘" in c["query"] or "hiring" in c["query"] for c in candidates))

    def test_custom_queries_included_once(self) -> None:
        cfg = demo_config()
        cfg["custom_queries"] = [
            {"query": "site:example.org 求推荐 AI 客服 -招聘", "mode": "demand"},
            {"query": "AI 客服 采购 招标", "mode": "company"},
            {"query": "   ", "mode": "demand"},
        ]
        candidates = generate_candidates(cfg, "demand")
        custom = [c for c in candidates if c["angle"] == "custom"]
        self.assertEqual(len(custom), 1)
        self.assertEqual(custom[0]["score"], 100.0)
        self.assertEqual(custom[0]["query"], "site:example.org 求推荐 AI 客服 -招聘")
        company = [c for c in generate_candidates(cfg, "company") if c["angle"] == "custom"]
        self.assertEqual([c["query"] for c in company], ["AI 客服 采购 招标"])

    def test_select_diverse_gives_broad_mix(self) -> None:
        candidates = generate_candidates(demo_config(), "demand")
        selected = select_diverse(candidates, 24)
        self.assertEqual(len(selected), 24)
        self.assertGreaterEqual(len({c["channel"] for c in selected}), 5)
        self.assertGreaterEqual(len({c["angle"] for c in selected}), 5)
        self.assertEqual(selected, sorted(selected, key=lambda q: (-q["score"], q["query"])))
        self.assertEqual(select_diverse(candidates, 0), [])
        self.assertEqual(len(select_diverse(candidates, 99999)), len(candidates))

    def test_build_plan_and_limit(self) -> None:
        cfg = demo_config()
        plan = build_plan(cfg, "demand", limit=5)
        self.assertEqual(plan["mode"], "demand")
        self.assertEqual(plan["limit"], 5)
        self.assertEqual(plan["selected_count"], 5)
        self.assertEqual(len(plan["queries"]), 5)
        self.assertLessEqual(plan["candidate_count"], len(generate_candidates(cfg, "demand")))
        self.assertGreaterEqual(plan["candidate_count"], 5)
        self.assertEqual(plan["excluded_done"], 0)
        huge = build_plan(cfg, "demand", limit=100000)
        self.assertEqual(huge["limit"], cfg["query_plan"]["max_limit"])
        only = build_plan(cfg, "demand", channels=["zhihu"], angles=["recommend"], limit=4)
        self.assertTrue(all(q["channel"] == "zhihu" and q["angle"] == "recommend" for q in only["queries"]))

    def test_register_and_mark_history(self) -> None:
        cfg = demo_config()
        plan = build_plan(cfg, "demand", limit=3)
        history: dict = {"version": 1, "queries": {}}
        register_plan(history, plan)
        register_plan(history, plan)
        first = plan["queries"][0]
        self.assertEqual(history["queries"][first["id"]]["plan_count"], 2)
        self.assertEqual(history_stats(history), {"planned": 3, "done": 0, "pending": 3})
        mark_query_done(history, qid=first["id"], results=4)
        self.assertEqual(history["queries"][first["id"]]["results"], 4)
        self.assertEqual(history_stats(history)["done"], 1)
        next_plan = build_plan(cfg, "demand", limit=3, exclude_done=True, history=history)
        self.assertNotIn(first["id"], [q["id"] for q in next_plan["queries"]])
        self.assertGreaterEqual(next_plan["excluded_done"], 1)
        self.assertEqual(len(next_plan["queries"]), 3)

    def test_mark_done_by_query_text_and_find(self) -> None:
        history: dict = {"version": 1, "queries": {}}
        entry = mark_query_done(history, query="  AI   客服 ", results=2)
        self.assertEqual(entry["query"], "AI 客服")
        self.assertEqual(find_query_id(history, "ai 客服"), entry and list(history["queries"])[0])
        self.assertIsNone(find_query_id(history, "不存在"))
        record = {"query": "ai  客服", "query_id": "", "title": "x"}
        mark_done_for_record(history, record, now="2026-12-19T00:00:00Z")
        qid = find_query_id(history, "ai 客服")
        self.assertEqual(history["queries"][qid]["last_run_at"], "2026-12-19T00:00:00Z")
        with self.assertRaises(PlannerError):
            mark_query_done(history)

    def test_validate_mode_and_channels(self) -> None:
        self.assertEqual(validate_mode("DEMAND"), "demand")
        self.assertEqual(validate_mode("company"), "company")
        with self.assertRaises(PlannerError):
            validate_mode("other")
        self.assertEqual(normalize_channel_list(["知乎", "reddit.com", "x", "reddit"]), ["zhihu", "reddit", "x"])
        self.assertEqual(normalize_channel_list(None), [])

    def test_mentions_region(self) -> None:
        self.assertTrue(mentions_region("深圳跨境电商公司", "深圳市"))
        self.assertTrue(mentions_region("广东省广州市", "广东"))
        self.assertTrue(mentions_region("SaaS in Singapore", "singapore"))
        self.assertFalse(mentions_region("SaaS company", ""))
        self.assertFalse(mentions_region("SaaS company", "北京"))


if __name__ == "__main__":
    unittest.main()
