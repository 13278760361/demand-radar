from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

import support
from demandradar.config import demo_config
from demandradar.leads import ingest_records


class SkillBundleTests(unittest.TestCase):
    def test_skill_frontmatter_and_entrypoint(self) -> None:
        text = (support.ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\n"))
        header = text.split("---\n", 2)[1]
        name = re.search(r"^name:\s*(\S+)\s*$", header, re.M)
        self.assertIsNotNone(name)
        self.assertRegex(name.group(1), r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
        self.assertEqual(name.group(1), "demand-radar")
        description = re.search(r'^description:\s*"(.+)"\s*$', header, re.M)
        self.assertIsNotNone(description)
        self.assertGreater(len(description.group(1)), 40)
        self.assertLessEqual(len(description.group(1)), 1024)
        self.assertIn("whenToUse:", header)
        for phrase in ("只处理公开可访问的信息", "永不自动发送", "review", "annotate", "report"):
            self.assertIn(phrase, text)

    def test_documented_local_resources_exist(self) -> None:
        root = support.ROOT
        for rel in ("references/query-playbook.md", "references/data-and-cli.md", "references/quality-and-safety.md", "examples/import-example.json", "templates/search-results.template.json", "scripts/demandradar.py"):
            self.assertTrue((root / rel).is_file(), rel)
        for doc in ("SKILL.md", "README.md"):
            text = (root / doc).read_text(encoding="utf-8")
            for rel in re.findall(r"`((?:references|examples|templates|scripts|tests)/[^`\s]+?\.(?:md|json|py))`", text):
                self.assertTrue((root / rel).is_file(), f"{doc} -> {rel}")

    def test_compiled_cache_not_required_and_examples_parse(self) -> None:
        for path in support.ROOT.rglob("*.json"):
            with self.subTest(path=path.name):
                json.loads(path.read_text(encoding="utf-8-sig"))
        self.assertTrue((support.ROOT / "README.md").is_file())

    def test_import_example_works_with_demo_profile(self) -> None:
        records = json.loads((support.ROOT / "examples" / "import-example.json").read_text(encoding="utf-8"))
        self.assertEqual(len(records), 3)
        leads: list[dict] = []
        result = ingest_records(leads, records, demo_config())
        self.assertEqual((result["added"], result["error_count"]), (3, 0))
        self.assertEqual({lead["kind"] for lead in leads}, {"demand", "company"})
        self.assertEqual({lead["source"] for lead in leads}, {"zhihu", "reddit", "cn_directories"})
        self.assertTrue(all(lead["score"] >= 45 for lead in leads))


if __name__ == "__main__":
    unittest.main()
