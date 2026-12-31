from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import support
from demandradar.utils import (
    atomic_write_json,
    canonical_source,
    contains_term,
    days_since,
    detect_channel_from_url,
    detect_language,
    display_date,
    normalize_languages,
    normalize_url,
    now_iso,
    parse_datetime,
    query_id,
    safe_json_for_html,
    split_list,
    strip_html,
    unique_preserve,
)


class DateTimeTests(unittest.TestCase):
    def test_iso_and_epoch(self) -> None:
        self.assertEqual(parse_datetime("2026-12-19T03:04:05Z"), datetime(2026, 12, 19, 3, 4, 5, tzinfo=timezone.utc))
        # Naive timestamps are treated as UTC unless the source supplied an offset.
        self.assertEqual(parse_datetime("2026-12-19 11:04:05"), datetime(2026, 12, 19, 11, 4, 5, tzinfo=timezone.utc))
        self.assertEqual(parse_datetime("2026-12-19 11:04:05+08:00"), datetime(2026, 12, 19, 3, 4, 5, tzinfo=timezone.utc))
        stamp = datetime(2026, 12, 19, tzinfo=timezone.utc)
        self.assertEqual(parse_datetime(stamp.timestamp()), stamp)
        self.assertEqual(parse_datetime(str(round(stamp.timestamp()))), stamp)

    def test_relative_dates(self) -> None:
        now = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
        self.assertEqual(parse_datetime("3天前", now=now), now - timedelta(days=3))
        self.assertEqual(parse_datetime("2小时前", now=now), now - timedelta(hours=2))
        self.assertEqual(parse_datetime("5 days ago", now=now), now - timedelta(days=5))
        self.assertEqual(parse_datetime("昨天", now=now), now - timedelta(days=1))
        self.assertEqual(parse_datetime("刚刚", now=now), now)

    def test_month_day_rolls_back_year(self) -> None:
        now = datetime(2026, 1, 5, tzinfo=timezone.utc)
        self.assertEqual(parse_datetime("12月18日", now=now), datetime(2025, 12, 18, tzinfo=timezone.utc))
        self.assertEqual(parse_datetime("1月2日", now=now), datetime(2026, 1, 2, tzinfo=timezone.utc))

    def test_unknown_and_days_since_future(self) -> None:
        self.assertIsNone(parse_datetime("not a date"))
        self.assertIsNone(parse_datetime(""))
        now = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
        self.assertIsNone(days_since("", now=now))
        self.assertEqual(days_since("2026-12-20T12:00:00Z", now=now), 0.0)
        self.assertEqual(days_since("2026-12-17T12:00:00Z", now=now), 2.0)

    def test_display_date_uses_china_time(self) -> None:
        self.assertEqual(display_date("2026-12-19T23:30:00Z"), "2026-12-20")
        self.assertEqual(display_date("2026-12-18T03:00:00Z"), "2026-12-18")
        self.assertEqual(display_date("原文日期"), "原文日期")

    def test_now_iso_is_utc(self) -> None:
        self.assertRegex(now_iso(), r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


class TextTests(unittest.TestCase):
    def test_strip_html_removes_scripts_and_markup(self) -> None:
        raw = '<script>alert("x")</script><p>Hello&nbsp;<b>世界</b></p>'
        self.assertEqual(strip_html(raw), "Hello 世界")
        long = strip_html("a" * 30, limit=10)
        self.assertLessEqual(len(long), 10)
        self.assertTrue(long.endswith("…"))

    def test_language_detection(self) -> None:
        self.assertEqual(detect_language("请问有没有客服机器人推荐"), "zh")
        self.assertEqual(detect_language("Looking for a customer support tool"), "en")
        self.assertEqual(detect_language("AI客服"), "zh")
        self.assertEqual(detect_language("12345 !!!"), "unknown")
        self.assertEqual(detect_language(""), "unknown")

    def test_language_normalization_and_scalars(self) -> None:
        self.assertEqual(normalize_languages("中文, English；en"), ["zh", "en"])
        self.assertEqual(normalize_languages("EN"), ["en"])
        self.assertEqual(normalize_languages(["zh", "zh", "ja"]), ["zh", "ja"])
        self.assertEqual(normalize_languages(123), ["123"])
        self.assertEqual(normalize_languages(None), [])

    def test_split_list_and_unique(self) -> None:
        self.assertEqual(split_list("a,b，c;d；e\na"), ["a", "b", "c", "d", "e"])
        self.assertEqual(split_list(None), [])
        self.assertEqual(unique_preserve([{"a": 1}, {"a": 1}, {"a": 2}]), [{"a": 1}, {"a": 2}])

    def test_contains_term_respects_latin_word_boundaries(self) -> None:
        self.assertFalse(contains_term("email marketing automation", "AI"))
        self.assertFalse(contains_term("staff training is available", "AI"))
        self.assertTrue(contains_term("我们正在找 AI 客服", "AI"))
        self.assertTrue(contains_term("AI客服推荐", "AI"))
        self.assertTrue(contains_term("智能客服机器人", "客服"))
        self.assertTrue(contains_term("Looking for CUSTOMER service", "customer service"))
        self.assertFalse(contains_term("customer services", "customer service"))
        self.assertFalse(contains_term("anything", ""))


class UrlAndSourceTests(unittest.TestCase):
    def test_normalize_url(self) -> None:
        raw = "HTTPS://www.Example.com//a///b/?utm_source=x&utm_medium=y&id=1&flag=#frag"
        self.assertEqual(normalize_url(raw), "https://example.com/a/b?id=1&flag=")
        self.assertEqual(normalize_url("example.com/path"), "https://example.com/path")
        self.assertEqual(normalize_url("//example.com/x"), "https://example.com/x")
        self.assertEqual(normalize_url("javascript:alert(1)"), "javascript:alert(1)")
        self.assertEqual(normalize_url(""), "")

    def test_google_redirect_decoded(self) -> None:
        target = "https://www.reddit.com/r/shopify/comments/abc/?utm_source=x"
        wrapped = "https://www.google.com/url?q=https%3A%2F%2Fwww.reddit.com%2Fr%2Fshopify%2Fcomments%2Fabc%2F%3Futm_source%3Dx&sa=U"
        self.assertEqual(normalize_url(wrapped), "https://reddit.com/r/shopify/comments/abc")

    def test_channel_detection(self) -> None:
        self.assertEqual(detect_channel_from_url("https://www.zhihu.com/question/1"), "zhihu")
        self.assertEqual(detect_channel_from_url("https://old.reddit.com/r/x"), "reddit")
        self.assertEqual(detect_channel_from_url("https://news.ycombinator.com/item?id=1"), "hackernews")
        self.assertEqual(detect_channel_from_url("https://www.kuaishou.com/short-video/abc"), "kuaishou")
        self.assertEqual(detect_channel_from_url("https://v.kuaishou.com/abc"), "kuaishou")
        self.assertEqual(detect_channel_from_url("https://www.gifshow.com/s/abc"), "kuaishou")
        self.assertEqual(detect_channel_from_url("not a url"), "web")

    def test_canonical_source(self) -> None:
        self.assertEqual(canonical_source("web", "https://www.xiaohongshu.com/explore/1"), "xiaohongshu")
        self.assertEqual(canonical_source("google", "https://example.org/post"), "web")
        self.assertEqual(canonical_source("知乎", ""), "zhihu")
        self.assertEqual(canonical_source("快手", ""), "kuaishou")
        self.assertEqual(canonical_source("gifshow.com", ""), "kuaishou")
        self.assertEqual(canonical_source("reddit.com", ""), "reddit")
        self.assertEqual(canonical_source("", "https://www.linkedin.com/posts/1"), "linkedin")
        self.assertEqual(canonical_source("未知站点", ""), "未知站点")

    def test_ids_deterministic(self) -> None:
        self.assertEqual(query_id("  AI  客服 "), query_id("ai 客服"))
        self.assertNotEqual(query_id("AI客服"), query_id("AI 客服"))
        self.assertTrue(query_id("abc").startswith("q_"))


class JsonFileTests(unittest.TestCase):
    def test_safe_json_escapes_script_breakout(self) -> None:
        text = safe_json_for_html({"x": "</script><script>alert(1)</script>&\u2028"})
        self.assertNotIn("</script>", text)
        self.assertNotIn("<", text)
        self.assertIn("\\u003c/script", text)
        self.assertEqual(json.loads(text)["x"], "</script><script>alert(1)</script>&\u2028")

    def test_atomic_write_json(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "nested" / "data.json"
            atomic_write_json(path, {"中文": [1, 2]})
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"中文": [1, 2]})
            self.assertEqual([p.name for p in path.parent.glob("*.json")], ["data.json"])


if __name__ == "__main__":
    unittest.main()
