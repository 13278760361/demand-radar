from __future__ import annotations

import copy
import unittest
from datetime import datetime, timezone

import support
from demandradar import constants as C
from demandradar.config import demo_config
from demandradar.leads import (
    annotate_lead,
    apply_contacts,
    extract_contacts,
    find_lead,
    ingest_records,
    lead_contact_summary,
    lead_public_dict,
    lead_stats,
    sort_leads,
    stats_lines,
    update_lead_fields,
    upsert_lead,
)


class ContactTests(unittest.TestCase):
    def test_email_and_phone_extraction_privacy(self) -> None:
        text = "商务合作 sales@acme.cn；电话 +86 138 0013 8000 或 13800138000；座机 0755-12345678。"
        cfg = demo_config()
        contacts = extract_contacts(text, cfg)
        self.assertEqual(contacts["emails"], ["sales@acme.cn"])
        self.assertIn("+8613800138000", contacts["phones"])
        self.assertIn("075512345678", contacts["phones"])
        # The same mobile written with and without +86 appears only once.
        self.assertEqual(sum("13800138000" in p for p in contacts["phones"]), 1)
        self.assertEqual(contacts["wechat"], [])
        cfg["privacy"]["allow_phone"] = False
        self.assertEqual(extract_contacts(text, cfg)["phones"], [])
        cfg["privacy"]["extract_contacts"] = False
        self.assertEqual(extract_contacts(text, cfg), {"emails": [], "phones": [], "wechat": [], "telegram": [], "whatsapp": []})

    def test_social_handles_are_opt_in(self) -> None:
        text = (
            "微信：Abc_12345；Telegram: @demo_user；https://t.me/another_user；"
            "https://wa.me/8613800138000；WhatsApp: +86 139 0013 9000"
        )
        cfg = demo_config()
        self.assertEqual(extract_contacts(text, cfg)["wechat"], [])
        cfg["privacy"]["allow_social"] = True
        contacts = extract_contacts(text, cfg)
        self.assertIn("Abc_12345", contacts["wechat"])
        self.assertIn("demo_user", contacts["telegram"])
        self.assertIn("another_user", contacts["telegram"])
        self.assertIn("+8613800138000", contacts["whatsapp"])
        self.assertIn("+8613900139000", contacts["whatsapp"])

    def test_placeholders_and_image_names_are_ignored(self) -> None:
        cfg = demo_config()
        contacts = extract_contacts("name@example.com logo@2x.png your.name@acme.cn test@test.com", cfg)
        self.assertEqual(contacts["emails"], [])

    def test_explicit_contacts_override_privacy_extraction_and_normalize(self) -> None:
        record = support.make_record(
            snippet="没有公开联系方式",
            email="Sales@Acme.CN",
            phone="138-0013-8000",
            wechat="@AcmeWechat",
            telegram="https://t.me/acme_support",
            whatsapp="+86 139 0013 9000",
        )
        from demandradar.leads import normalize_record

        lead = normalize_record(record, demo_config())
        self.assertEqual(lead["contacts"]["emails"], ["sales@acme.cn"])
        self.assertEqual(lead["contacts"]["phones"], ["+8613800138000"])
        self.assertEqual(lead["contacts"]["wechat"], ["AcmeWechat"])
        self.assertEqual(lead["contacts"]["telegram"], ["https://t.me/acme_support"])
        self.assertEqual(lead["contacts"]["whatsapp"], ["+8613900139000"])


class NormalizeAndMergeTests(unittest.TestCase):
    def test_normalize_record_shape(self) -> None:
        lead = support.make_lead(
            title="<b>求推荐 AI 客服</b>",
            published_at="2026-12-18T08:00:00Z",
            email="Sales@Acme.cn",
            author_url="https://www.zhihu.com/people/x?utm_source=a",
            kind="需求",
        )
        self.assertTrue(lead["id"].startswith("ld_"))
        self.assertEqual(lead["title"], "求推荐 AI 客服")
        self.assertEqual(lead["kind"], "demand")
        self.assertEqual(lead["source"], "zhihu")
        self.assertEqual(lead["url"], "https://zhihu.com/question/123456")
        self.assertEqual(lead["author_url"], "https://zhihu.com/people/x")
        self.assertEqual(lead["language"], "zh")
        self.assertEqual(lead["status"], "new")
        self.assertIn("sales@acme.cn", lead["contacts"]["emails"])
        self.assertIn("客服自动化", lead["matched_keywords"])
        self.assertGreaterEqual(lead["score"], 70)
        self.assertEqual(lead["grade"], "A")
        self.assertEqual(lead["review"]["verdict"], "unreviewed")
        self.assertEqual(len(lead["sources"]), 1)

    def test_company_kind_detected(self) -> None:
        lead = support.make_lead(kind="公司", source="qcc.com", title="深圳市某电商有限公司", snippet="跨境电商独立站 DTC 品牌，正在招聘客服并扩张东南亚。", url="https://www.qcc.com/firm/abc")
        self.assertEqual(lead["kind"], "company")
        self.assertEqual(lead["source"], "cn_directories")
        self.assertTrue(any("东南亚" in reason for reason in lead["score_reasons"]))

    def test_invalid_records_rejected(self) -> None:
        from demandradar.leads import normalize_record

        for overrides in (
            {"title": ""},
            {"url": ""},
            {"url": "javascript:alert(1)"},
            {"url": "ftp://example.org/file"},
        ):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                normalize_record(support.make_record(**overrides), demo_config())

    def test_dedupe_by_normalized_url_and_merge_preserves_workflow(self) -> None:
        cfg = demo_config()
        leads: list[dict] = []
        first = support.make_record(snippet="求推荐 AI 客服，夜里没人回消息。", email="sales@acme.cn")
        result = ingest_records(leads, [first], cfg)
        self.assertEqual((result["added"], result["updated"], result["error_count"]), (1, 0, 0))
        lead = leads[0]
        annotate_lead(lead, cfg, verdict="qualified", urgency="high", reason="明确求推荐", reply="你好，可以这样解决。", reviewer="tester")
        update_lead_fields(lead, cfg, status="contacted", notes="已人工核对原帖")
        old_id = lead["id"]

        second = support.make_record(
            url="https://zhihu.com/question/123456?utm_campaign=retry&utm_source=other#top",
            snippet="我们做 Shopify 独立站，客服回复慢，夜里没人回消息。想找客服机器人或客服自动化工具，预算每月 500 元。也欢迎邮件联系：hello@acme.cn。",
            author="",
            query="AI 客服 哪家好",
            email="second@acme.cn",
            published_at="2026-12-19T08:00:00Z",
        )
        result = ingest_records(leads, [second], cfg)
        self.assertEqual((result["added"], result["updated"]), (0, 1))
        self.assertEqual(len(leads), 1)
        lead = leads[0]
        self.assertEqual(lead["id"], old_id)
        self.assertEqual(lead["status"], "contacted")
        self.assertEqual(lead["notes"], "已人工核对原帖")
        self.assertEqual(lead["review"]["verdict"], "qualified")
        self.assertEqual(lead["review"]["reply"], "你好，可以这样解决。")
        self.assertEqual(len(lead["queries"]), 2)
        self.assertIn("second@acme.cn", lead["contacts"]["emails"])
        self.assertIn("hello@acme.cn", lead["contacts"]["emails"])
        self.assertEqual(len(lead["contacts"]["emails"]), len(set(lead["contacts"]["emails"])))

    def test_ingest_collects_row_errors_and_success_indices(self) -> None:
        cfg = demo_config()
        leads: list[dict] = []
        records = [
            support.make_record(),
            {"title": "坏记录", "url": ""},
            support.make_record(url="https://www.reddit.com/r/shopify/comments/abc", source="reddit", title="Looking for an AI customer support tool", snippet="Need a tool for after-hours chats."),
        ]
        result = ingest_records(leads, records, cfg)
        self.assertEqual(result["added"], 2)
        self.assertEqual(result["error_count"], 1)
        self.assertEqual(result["skipped"], 1)
        self.assertEqual(result["succeeded_indices"], [0, 2])
        self.assertEqual(result["errors"][0]["index"], 1)
        self.assertEqual(len(result["ids"]), 2)
        self.assertEqual(len(result["items"]), 2)
        self.assertEqual(lead_contact_summary(leads[0]), "未发现公开联系方式")

    def test_unknown_source_url_detection_and_empty_results(self) -> None:
        cfg = demo_config()
        result = ingest_records([], [], cfg)
        self.assertEqual(result["added"], 0)
        lead = support.make_lead(url="https://example.org/blog/post", source="UnknownSite")
        self.assertEqual(lead["source"], "unknownsite")
        self.assertEqual(lead["url"], "https://example.org/blog/post")


class ReviewAndStatsTests(unittest.TestCase):
    def test_annotate_and_update_validation(self) -> None:
        cfg = demo_config()
        lead = support.make_lead()
        annotate_lead(lead, cfg, verdict="maybe", urgency="HIGH", reason="有痛点但没明确预算", reply="", reviewer="agent")
        self.assertEqual(lead["review"]["verdict"], "maybe")
        self.assertEqual(lead["review"]["urgency"], "high")
        self.assertEqual(lead["review"]["reviewer"], "agent")
        self.assertTrue(lead["review"]["reviewed_at"])
        with self.assertRaises(ValueError):
            annotate_lead(lead, cfg, verdict="unreviewed")
        with self.assertRaises(ValueError):
            annotate_lead(lead, cfg, verdict="invalid")
        update_lead_fields(lead, cfg, append_note="第一次跟进")
        update_lead_fields(lead, cfg, append_note="第二次跟进", status="replied")
        self.assertEqual(lead["notes"], "第一次跟进\n第二次跟进")
        self.assertEqual(lead["status"], "replied")
        with self.assertRaises(ValueError):
            update_lead_fields(lead, cfg, status="not-a-status")

    def test_apply_contacts_and_summary(self) -> None:
        cfg = demo_config()
        lead = support.make_lead()
        before = lead["score"]
        apply_contacts(lead, {"emails": ["Sales@Acme.cn"], "phones": ["13800138000"], "wechat": ["acme_cs"]}, cfg)
        self.assertIn("sales@acme.cn", lead["contacts"]["emails"])
        self.assertIn("+8613800138000", lead["contacts"]["phones"])
        self.assertGreaterEqual(lead["score"], before)
        self.assertIn("邮箱 sales@acme.cn", lead_contact_summary(lead))
        self.assertIn("电话 +8613800138000", lead_contact_summary(lead))
        self.assertIn("微信 acme_cs", lead_contact_summary(lead))

    def test_public_dict_does_not_expose_review_reply_twice(self) -> None:
        cfg = demo_config()
        lead = support.make_lead()
        annotate_lead(lead, cfg, verdict="qualified", reply="建议回复文本", reason="理由")
        public = lead_public_dict(lead)
        self.assertEqual(public["reply"], "建议回复文本")
        self.assertNotIn("reply", public["review"])
        self.assertIn("signals", public)
        self.assertNotIn("signals", lead_public_dict(lead, include_internal=False))

    def test_sort_and_stats(self) -> None:
        cfg = demo_config()
        high = support.make_lead(url="https://zhihu.com/question/1")
        low = support.make_lead(url="https://zhihu.com/question/2", title="客服机器人好用吗？分享踩坑经历", snippet="经验分享，没有需求。", published_at="2025-01-01T00:00:00Z")
        rejected = support.make_lead(url="https://www.reddit.com/r/x/comments/3", title="Looking for AI customer support", snippet="Looking for a tool for our store.", source="reddit")
        annotate_lead(rejected, cfg, verdict="reject", reason="广告")
        annotate_lead(high, cfg, verdict="qualified", reason="明确需求")
        update_lead_fields(low, cfg, status="ignored")
        high["score"], low["score"], rejected["score"] = 80, 50, 90
        high["grade"], low["grade"], rejected["grade"] = "A", "B", "A"
        ordered = sort_leads([low, rejected, high])
        self.assertEqual([l["id"] for l in ordered], [high["id"], low["id"], rejected["id"]])
        stats = lead_stats([high, low, rejected], history={"queries": {"q1": {"last_run_at": "x"}, "q2": {}}})
        self.assertEqual(stats["total"], 3)
        self.assertEqual(stats["by_verdict"]["qualified"], 1)
        self.assertEqual(stats["by_verdict"]["reject"], 1)
        self.assertEqual(stats["by_status"]["ignored"], 1)
        self.assertEqual(stats["queries"], {"planned": 2, "done": 1})
        self.assertEqual(stats["by_grade"], {"A": 2, "B": 1, "C": 0})
        lines = stats_lines(stats)
        self.assertTrue(any("总线索：3" in line for line in lines))
        self.assertTrue(any("搜索查询：已完成 1 / 计划 2" in line for line in lines))


if __name__ == "__main__":
    unittest.main()
