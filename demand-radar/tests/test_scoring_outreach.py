from __future__ import annotations

import copy
import unittest
from datetime import datetime, timezone

import support
from demandradar.config import demo_config
from demandradar.leads import normalize_record
from demandradar.outreach import apply_draft, build_draft, choose_language
from demandradar.scoring import grade_for_score, has_contact, score_lead


NOW = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)


def score_record(record: dict, config: dict | None = None) -> dict:
    return normalize_record(record, config or demo_config(), now=NOW)


class ScoringTests(unittest.TestCase):
    def test_strong_intent_beats_weak_or_neutral(self) -> None:
        strong = score_record(support.make_record())
        neutral = score_record(
            support.make_record(
                title="客服机器人好用吗？分享下我们的使用经验",
                snippet="聊聊我们使用客服机器人的经验，踩过一些坑，以及人工客服和 AI 客服如何配合。",
                published_at="2026-12-18T08:00:00Z",
            )
        )
        self.assertGreater(strong["score"], neutral["score"])
        self.assertIn("求推荐", " ".join(strong["matched_intent"]))
        self.assertEqual(neutral["matched_intent"], [])

    def test_short_latin_keyword_does_not_match_inside_words(self) -> None:
        cfg = demo_config()
        cfg["target"].update({"keywords": ["AI"], "pain_points": [], "competitors": [], "exclude_keywords": []})
        lead = score_record(
            support.make_record(
                title="Email automation tips for support teams",
                snippet="How to improve email reply speed and training materials.",
                url="https://example.org/blog/email-tips",
                source="web",
                language="en",
            ),
            cfg,
        )
        self.assertNotIn("AI", lead["matched_keywords"])
        self.assertEqual(lead["matched_keywords"], [])
        positive = score_record(
            support.make_record(title="We need an AI support tool", snippet="AI for customer support replies.", source="reddit", url="https://reddit.com/r/x/comments/ai"),
            cfg,
        )
        self.assertIn("AI", positive["matched_keywords"])

    def test_exclude_keyword_is_hard_demotion(self) -> None:
        cfg = demo_config()
        cfg["target"]["exclude_keywords"] = ["培训课程"]
        lead = score_record(
            support.make_record(
                title="求推荐 AI 客服 培训课程，预算充足",
                snippet="我们正在找 AI 客服机器人，也对比客服自动化工具，预算每月 5000 元，想换掉 Zendesk。",
                email="sales@acme.cn",
            ),
            cfg,
        )
        self.assertLess(lead["score"], cfg["scoring"]["grade_b"])
        self.assertEqual(lead["grade"], "C")
        self.assertTrue(lead["signals"]["excluded"])
        self.assertTrue(any("命中排除词" in reason for reason in lead["score_reasons"]))

    def test_recency_and_unknown_date(self) -> None:
        fresh = score_record(support.make_record(published_at="2026-12-18T12:00:00Z"))
        older = score_record(support.make_record(published_at="2026-03-01T00:00:00Z"))
        unknown = score_record(support.make_record(published_at=""))
        self.assertGreater(fresh["score"], older["score"])
        self.assertGreater(fresh["score"], unknown["score"])
        self.assertEqual(older["signals"]["recency_points"], 0)
        self.assertEqual(unknown["signals"]["recency_points"], 3)
        self.assertTrue(any("24 小时内" in reason or "1 天前" in reason or "约 1 天前" in reason for reason in fresh["score_reasons"]))

    def test_contacts_contribute_to_score(self) -> None:
        without = score_record(support.make_record())
        with_contact = score_record(support.make_record(email="sales@acme.cn"))
        self.assertFalse(has_contact(without))
        self.assertTrue(has_contact(with_contact))
        self.assertEqual(with_contact["signals"]["contact_points"], 5)
        self.assertEqual(with_contact["score"], without["score"] + 5)

    def test_company_score_uses_fit_region_and_growth(self) -> None:
        good = normalize_record(
            support.make_record(
                title="深圳市跨境客服机器人有限公司",
                snippet="跨境电商独立站 DTC 品牌，正在招聘客服并扩张东南亚市场，计划采购 AI 客服。",
                url="https://www.qcc.com/firm/good",
                source="qcc.com",
                kind="company",
                published_at="2026-12-18T00:00:00Z",
            ),
            demo_config(),
            now=NOW,
        )
        weak = normalize_record(
            support.make_record(
                title="某餐饮管理有限公司",
                snippet="传统餐饮门店经营。",
                url="https://www.qcc.com/firm/weak",
                source="qcc.com",
                kind="company",
                published_at="2026-12-18T00:00:00Z",
            ),
            demo_config(),
            now=NOW,
        )
        self.assertGreater(good["score"], weak["score"])
        self.assertGreaterEqual(good["signals"]["fit_points"], 30)
        self.assertEqual(good["signals"]["region_points"], 10)
        self.assertGreater(good["signals"]["growth_points"], 0)
        self.assertTrue(any("匹配目标行业" in r for r in good["score_reasons"]))
        self.assertTrue(any("匹配目标地区" in r for r in good["score_reasons"]))
        self.assertEqual(weak["signals"]["fit_points"], 0)

    def test_grade_thresholds_and_rescore(self) -> None:
        cfg = demo_config()
        self.assertEqual(grade_for_score(70, cfg), "A")
        self.assertEqual(grade_for_score(69, cfg), "B")
        self.assertEqual(grade_for_score(45, cfg), "B")
        self.assertEqual(grade_for_score(44, cfg), "C")
        lead = score_record(support.make_record())
        old_score = lead["score"]
        cfg["target"]["keywords"] = []
        cfg["target"]["pain_points"] = []
        cfg["target"]["competitors"] = []
        score_lead(lead, cfg, now=NOW)
        self.assertLess(lead["score"], old_score)


class OutreachTests(unittest.TestCase):
    def test_chinese_demand_draft(self) -> None:
        cfg = demo_config()
        lead = support.make_lead()
        text, language = build_draft(lead, cfg)
        self.assertEqual(language, "zh")
        self.assertIn("AI 客服机器人", text)
        self.assertIn("Lin", text)
        self.assertIn("知乎", text)
        self.assertIn("看到你在", text)
        self.assertTrue(text.endswith("。") or text.endswith("…"))

    def test_language_selection_and_override(self) -> None:
        cfg = demo_config()
        english = support.make_lead(
            title="Looking for an AI customer support tool",
            snippet="We need a tool for after-hours chats.",
            url="https://www.reddit.com/r/shopify/comments/en",
            source="reddit",
        )
        self.assertEqual(choose_language(english, cfg), "en")
        text, language = build_draft(english, cfg)
        self.assertEqual(language, "en")
        self.assertIn("Hi", text)
        self.assertIn("AI 客服机器人", text)
        cfg["outreach"]["language"] = "zh"
        self.assertEqual(choose_language(english, cfg), "zh")
        cfg["outreach"]["language"] = "auto"
        chinese = support.make_lead()
        cfg["outreach"]["language"] = "en"
        self.assertEqual(choose_language(chinese, cfg), "en")

    def test_draft_respects_max_chars(self) -> None:
        cfg = demo_config()
        cfg["outreach"]["max_chars"] = 100
        text, _ = build_draft(support.make_lead(), cfg)
        self.assertLessEqual(len(text), 100)
        self.assertTrue(text.endswith("…"))
        cfg["outreach"]["max_chars"] = 80
        text, _ = build_draft(support.make_lead(), cfg)
        self.assertLessEqual(len(text), 80)

    def test_company_draft_and_apply(self) -> None:
        cfg = demo_config()
        lead = support.make_lead(
            title="深圳市跨境客服机器人有限公司",
            snippet="跨境电商独立站 DTC 品牌，正在招聘客服并扩张东南亚市场。",
            url="https://www.qcc.com/firm/company",
            source="qcc.com",
            kind="company",
        )
        text, language = build_draft(lead, cfg)
        self.assertEqual(language, "zh")
        self.assertIn("贵司", text)
        self.assertIn("AI 客服机器人", text)
        result = apply_draft(lead, cfg)
        self.assertIs(result, lead)
        self.assertEqual(lead["draft"], text)
        self.assertEqual(lead["draft_language"], "zh")

    def test_matched_keyword_uses_word_boundary(self) -> None:
        cfg = demo_config()
        cfg["target"]["keywords"] = ["AI", "customer service"]
        lead = support.make_lead(
            title="Email automation for customer service teams",
            snippet="We need a tool to improve email replies and customer service quality.",
            url="https://www.reddit.com/r/x/comments/keyword",
            source="reddit",
        )
        text, _ = build_draft(lead, cfg)
        self.assertIn("customer service", text)
        self.assertNotIn("short AI comparison", text)


if __name__ == "__main__":
    unittest.main()
