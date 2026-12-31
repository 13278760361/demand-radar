#!/usr/bin/env python3
"""Build a synthetic dashboard preview with all contact-like fields removed.

Used only for the marketplace showcase image. The real product and the real
demo workspace are never modified.
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[1]
sys.path.insert(0, str(ROOT / "demand-radar" / "scripts"))

from demandradar.config import demo_config  # noqa: E402
from demandradar.demo import run_demo  # noqa: E402
from demandradar.leads import empty_contacts, lead_stats  # noqa: E402
from demandradar.reports import render_dashboard  # noqa: E402
from demandradar.scoring import score_lead  # noqa: E402
from demandradar.store import Workspace  # noqa: E402
from demandradar.utils import now_iso  # noqa: E402


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="demand-radar-xianyu-") as folder:
        workspace = Workspace(Path(folder) / "demo")
        run_demo(workspace, force=True)
        config = demo_config()
        data = workspace.load_leads()
        for lead in data["leads"]:
            # Marketplace-safe illustration: no contact chips or email-like text.
            lead["contacts"] = empty_contacts()
            lead["draft"] = ""
            score_lead(lead, config)
            # Also hide external-looking demo URLs from the marketplace screenshot.
            lead["url"] = ""
        history = workspace.load_history()
        stats = lead_stats(data["leads"], history=history)
        html = render_dashboard(
            data["leads"],
            config,
            stats,
            generated_at=now_iso(),
            serve=False,
        )
    target = SOURCE / "dashboard_clean.html"
    target.write_text(html, encoding="utf-8")
    (SOURCE / "dashboard_clean.md").write_text(
        "# 说明\n\n本页面由 demand-radar v1.1.0 的真实看板模板生成，14 条线索全部为合成演示数据，联系方式字段已清空，只用于闲鱼展示图截图。\n",
        encoding="utf-8",
    )
    print(f"built {target.relative_to(ROOT)} (synthetic, contacts cleared)")


if __name__ == "__main__":
    main()
