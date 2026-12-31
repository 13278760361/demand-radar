"""Shared helpers for the standard-library test suite."""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from demandradar import cli  # noqa: E402
from demandradar.config import demo_config, normalize_config  # noqa: E402
from demandradar.leads import normalize_record  # noqa: E402


def make_config(**target_overrides: Any) -> dict[str, Any]:
    config = demo_config()
    config.setdefault("target", {}).update(target_overrides)
    return normalize_config(config)


def make_record(**overrides: Any) -> dict[str, Any]:
    record: dict[str, Any] = {
        "title": "求推荐适合独立站的 AI 客服，夜间自动回复怎么解决？",
        "url": "https://www.zhihu.com/question/123456?utm_source=search#answer",
        "snippet": "我们做 Shopify 独立站，客服回复慢，夜里没人回消息。想找客服机器人或客服自动化工具，预算每月 500 元。",
        "author": "小陈",
        "published_at": "2026-12-18T08:00:00Z",
        "source": "zhihu",
        "query": "求推荐 AI 客服",
    }
    record.update(overrides)
    return record


def make_lead(**overrides: Any) -> dict[str, Any]:
    return normalize_record(make_record(**overrides), demo_config())


def invoke(argv: list[str], *, stdin_text: str | None = None) -> tuple[int, str, str]:
    """Call the CLI in-process and capture stdout/stderr."""
    out, err = io.StringIO(), io.StringIO()
    old_stdin = sys.stdin
    if stdin_text is not None:
        sys.stdin = io.StringIO(stdin_text)
    try:
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = cli.main(argv)
        except SystemExit as exc:
            # argparse handles --help and invalid choices by raising SystemExit.
            code = int(exc.code) if isinstance(exc.code, int) else (0 if exc.code is None else 1)
    finally:
        sys.stdin = old_stdin
    return int(code), out.getvalue(), err.getvalue()


class WorkspaceCase:
    """Mixin that creates a temporary CLI workspace for each test."""

    def setUp(self) -> None:  # noqa: D401
        super().setUp()  # type: ignore[misc]
        self._tmp = tempfile.TemporaryDirectory(prefix="demandradar-test-")
        self.home = str(Path(self._tmp.name) / "workspace")

    def tearDown(self) -> None:
        self._tmp.cleanup()
        super().tearDown()  # type: ignore[misc]

    def init_demo_workspace(self) -> None:
        code, out, err = invoke(["init", "--home", self.home, "--example", "--json"])
        self.assertEqual(code, 0, err)  # type: ignore[attr-defined]
        self.assertTrue(json.loads(out)["example"])


def parse_json(text: str) -> Any:
    return json.loads(text)
