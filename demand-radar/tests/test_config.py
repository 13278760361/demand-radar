from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import support
from demandradar.config import (
    ConfigError,
    build_config_from_values,
    default_config,
    demo_config,
    load_config,
    normalize_config,
    save_config,
    validate_config,
)


class ConfigTests(unittest.TestCase):
    def test_default_config_shape(self) -> None:
        cfg = default_config()
        self.assertEqual(cfg["version"], 1)
        self.assertEqual(cfg["target"]["languages"], ["zh", "en"])
        self.assertEqual(cfg["channels"], [])
        self.assertFalse(cfg["privacy"]["allow_private_hosts"])
        self.assertIn("demand_weights", cfg["scoring"])

    def test_demo_config_is_valid(self) -> None:
        cfg = demo_config()
        self.assertEqual(validate_config(cfg), [])
        self.assertEqual(cfg["product"]["name"], "AI 客服机器人")
        self.assertEqual(len(validate_config(cfg, mode="company")), 0)

    def test_missing_required_fields_are_blocking(self) -> None:
        with self.assertRaises(ConfigError) as ctx:
            validate_config(default_config())
        message = str(ctx.exception)
        for label in ("product.name", "product.description", "target.customer_profile", "target.keywords"):
            self.assertIn(label, message)

    def test_unknown_channel_is_blocking(self) -> None:
        cfg = demo_config()
        cfg["channels"] = ["zhihu", "not-a-channel"]
        with self.assertRaises(ConfigError) as ctx:
            validate_config(cfg)
        self.assertIn("not-a-channel", str(ctx.exception))

    def test_nonblocking_warnings(self) -> None:
        cfg = demo_config()
        cfg["product"]["value_proposition"] = ""
        cfg["target"]["pain_points"] = []
        cfg["target"]["competitors"] = []
        cfg["target"]["industry_keywords"] = []
        warnings = validate_config(cfg, mode="company")
        self.assertTrue(any("value_proposition" in w for w in warnings))
        self.assertTrue(any("pain_points" in w for w in warnings))
        self.assertTrue(any("competitors" in w for w in warnings))
        self.assertTrue(any("industry_keywords" in w for w in warnings))

    def test_build_from_values_coerces_lists_and_aliases(self) -> None:
        cfg = build_config_from_values(
            product_name="  测试产品 ",
            product_desc="描述",
            customer_profile="团队",
            keywords="AI客服，机器人;客服自动化\nAI客服",
            languages="中文,English",
            regions="中国大陆, 东南亚",
            channels=["知乎", "快手", "小红书"],
            sender_name="Lin",
        )
        self.assertEqual(cfg["product"]["name"], "测试产品")
        self.assertEqual(cfg["target"]["languages"], ["zh", "en"])
        self.assertEqual(cfg["target"]["keywords"], ["AI客服", "机器人", "客服自动化"])
        self.assertEqual(cfg["channels"], ["zhihu", "kuaishou", "xiaohongshu"])
        self.assertEqual(cfg["outreach"]["sender_name"], "Lin")

    def test_normalize_config_survives_bad_shapes_and_values(self) -> None:
        raw = {
            "product": "oops",
            "target": ["oops"],
            "channels": "知乎,weibo",
            "custom_queries": ["自定义查询", {"query": "另一条", "mode": "company"}, {"query": ""}, 42],
            "outreach": ["bad"],
            "query_plan": "bad",
            "scoring": {"grade_a": "bad", "grade_b": None, "demand_weights": ["bad"], "company_weights": {"fit": "oops"}},
            "privacy": {"respect_robots": "false", "allow_phone": "0", "allow_social": "yes", "extra": 1},
        }
        cfg = normalize_config(raw)
        self.assertIsInstance(cfg["product"], dict)
        self.assertIsInstance(cfg["target"], dict)
        self.assertEqual(cfg["channels"], ["zhihu", "weibo"])
        self.assertEqual(cfg["custom_queries"], [{"query": "自定义查询", "mode": "demand"}, {"query": "另一条", "mode": "company"}])
        self.assertEqual(cfg["outreach"]["max_chars"], 220)
        self.assertEqual(cfg["query_plan"]["max_limit"], 200)
        self.assertEqual(cfg["scoring"]["grade_a"], 70)
        self.assertEqual(cfg["scoring"]["grade_b"], 45)
        self.assertEqual(cfg["scoring"]["company_weights"]["fit"], 30)
        self.assertFalse(cfg["privacy"]["respect_robots"])
        self.assertFalse(cfg["privacy"]["allow_phone"])
        self.assertTrue(cfg["privacy"]["allow_social"])
        self.assertEqual(cfg["privacy"]["extra"], 1)

    def test_normalize_clamps_limits(self) -> None:
        cfg = normalize_config({"outreach": {"max_chars": 5}, "query_plan": {"max_limit": 10, "default_limit": 999}})
        self.assertEqual(cfg["outreach"]["max_chars"], 80)
        self.assertEqual(cfg["query_plan"]["default_limit"], 10)
        cfg = normalize_config({"outreach": {"max_chars": 5000}, "query_plan": {"max_limit": -1, "default_limit": 0}})
        self.assertEqual(cfg["outreach"]["max_chars"], 2000)
        self.assertEqual(cfg["query_plan"]["max_limit"], 1)
        self.assertEqual(cfg["query_plan"]["default_limit"], 1)

    def test_save_and_load_roundtrip_preserves_created_at(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            cfg = demo_config()
            path = save_config(home, cfg)
            first = load_config(home, required=True)
            self.assertEqual(path, home / "config.json")
            self.assertTrue(first["created_at"])
            first["target"]["keywords"].append("新关键词")
            save_config(home, first)
            second = load_config(home, required=True)
            self.assertEqual(second["created_at"], first["created_at"])
            self.assertIn("新关键词", second["target"]["keywords"])
            raw = json.loads(path.read_text(encoding="utf-8"))
            self.assertIn("updated_at", raw)

    def test_load_missing_or_wrong_shape(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            with self.assertRaises(ConfigError):
                load_config(home, required=True)
            self.assertEqual(load_config(home, required=False)["product"]["name"], "")
            (home / "config.json").write_text("[]", encoding="utf-8")
            with self.assertRaises(ConfigError):
                load_config(home, required=True)


if __name__ == "__main__":
    unittest.main()
