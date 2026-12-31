"""Offline demo data.

Everything here is synthetic.  URLs use example.com (reserved for
documentation) and contact details are samples; no real person or company is
represented.  The demo exists to exercise the full pipeline without network
access.
"""
from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from typing import Any

from .config import demo_config, save_config
from .leads import (
    annotate_lead,
    find_lead,
    ingest_records,
    lead_stats,
    sort_leads,
    update_lead_fields,
)
from .outreach import apply_draft
from .planner import mark_query_done
from .reports import export_csv, render_dashboard, render_markdown
from .store import Workspace
from .utils import now_iso, now_utc, to_iso


class DemoError(Exception):
    pass


def _days_ago(days: int, now) -> str:
    return to_iso(now - timedelta(days=days))


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def run_demo(ws: Workspace, *, force: bool = False) -> dict[str, Any]:
    if ws.config_exists() and not force:
        raise DemoError(
            f"{ws.home} 已有配置/数据。用 --force 重置演示数据，或换一个 --home，例如 .demandradar-demo-2。"
        )
    ws.ensure()
    now = now_utc()
    config = demo_config()
    save_config(ws.home, config)

    records: list[dict[str, Any]] = [
        {
            "title": "求推荐适合 Shopify 独立站的 AI 客服，能夜间自动回复吗？",
            "url": "https://example.com/demo/zhihu/1",
            "snippet": "我们做独立站，客服回复慢，夜里没人回消息。求推荐 AI 客服或客服机器人，预算每月 500 内，最好支持多语言。",
            "author": "跨境小陈",
            "published_at": _days_ago(1, now),
            "source": "zhihu",
            "query": "求推荐 AI 客服",
            "email": "sales@demo-brand.invalid",
        },
        {
            "title": "客服机器人哪家好？人工客服成本太高了",
            "url": "https://example.com/demo/xiaohongshu/2",
            "snippet": "做 DTC 独立站的姐妹们，有没有好用的客服机器人推荐？人工客服成本高，夜间咨询也接不住。",
            "author": "Mia_出海笔记",
            "published_at": _days_ago(2, now),
            "source": "xiaohongshu",
            "query": "客服机器人 哪家好",
            "phone": "+86 138 0013 8000",
        },
        {
            "title": "Looking for an AI customer support tool for our Shopify store (Gorgias alternative)",
            "url": "https://example.com/demo/reddit/3",
            "snippet": "We run a small DTC store and Gorgias is getting expensive. Looking for an AI customer support tool that can handle after-hours chats. Budget around $100/mo. Any recommendations?",
            "author": "shopify_founder",
            "published_at": _days_ago(3, now),
            "source": "reddit",
            "query": "looking for AI customer support",
            "email": "hello@demo-brand.invalid",
        },
        {
            "title": "Anyone using AI support automation for a DTC brand?",
            "url": "https://example.com/demo/x/4",
            "snippet": "We need 24/7 coverage for customer service but can't afford a night shift. Anyone using AI support automation? Looking for something that works with Shopify.",
            "author": "dtc_anna",
            "published_at": _days_ago(5, now),
            "source": "x",
            "query": "Gorgias alternative",
        },
        {
            "title": "独立站夜间客服扛不住了，求推荐能自动回复的 AI 客服工具",
            "url": "https://example.com/demo/douyin/13",
            "snippet": "做 Shopify 独立站和 DTC 出海，客服回复慢、夜里没人回消息。有没有好用的客服机器人或客服自动化工具？预算每月 500 内，支持多语言最好。",
            "author": "跨境阿凯",
            "published_at": _days_ago(2, now),
            "source": "douyin",
            "query": "求推荐 AI 客服 site:douyin.com",
        },
        {
            "title": "快手小店咨询太多，求推荐客服机器人，人工客服成本太高了",
            "url": "https://example.com/demo/kuaishou/14",
            "snippet": "刚开始做快手小店，咨询量上来了，人工客服成本高，夜里没人回消息。想找 AI 客服或客服自动化工具，主要回复售前售后常见问题。",
            "author": "小店店主阿芳",
            "published_at": _days_ago(4, now),
            "source": "kuaishou",
            "query": "客服机器人 哪家好 (site:kuaishou.com OR site:gifshow.com)",
        },
        {
            "title": "Need someone to set up AI customer service for ecommerce store",
            "url": "https://example.com/demo/upwork/5",
            "snippet": "Project: configure AI customer service for a Shopify store, including multilingual replies and night coverage. Budget $500. Need help from someone who has done this before.",
            "author": "client_219",
            "published_at": _days_ago(1, now),
            "source": "upwork",
            "query": "AI 客服 外包",
        },
        {
            "title": "Zendesk 太贵了，小团队想换客服系统",
            "url": "https://example.com/demo/zhihu/6",
            "snippet": "Zendesk 对 5 人小团队太贵，想找一个平替，最好能自动回复常见问题，支持中英文。",
            "author": "小团队阿杰",
            "published_at": _days_ago(7, now),
            "source": "zhihu",
            "query": "Zendesk 替代",
        },
        {
            "title": "DTC 品牌招聘客服负责人，正在搭建海外客服团队",
            "url": "https://example.com/demo/linkedin/7",
            "snippet": "We are hiring a customer support lead for our DTC brand. The team is expanding overseas and needs to improve response time and multilingual support.",
            "author": "Hiring Manager",
            "published_at": _days_ago(10, now),
            "source": "linkedin",
            "query": "招聘 客服",
        },
        {
            "title": "跨境电商客服自动化趋势与案例解读",
            "url": "https://example.com/demo/wechat/8",
            "snippet": "本文盘点跨境电商客服自动化趋势，并介绍 AI 客服机器人在独立站的应用案例。",
            "author": "行业观察",
            "published_at": _days_ago(20, now),
            "source": "wechat_articles",
            "query": "跨境电商 客服自动化",
        },
        {
            "title": "想找靠谱的客服外包团队，有推荐吗？",
            "url": "https://example.com/demo/xiaohongshu/9",
            "snippet": "最近咨询量上来了，想找客服外包团队，最好也懂 AI 客服工具。有推荐的吗？",
            "author": "小鱼做跨境",
            "published_at": _days_ago(4, now),
            "source": "xiaohongshu",
            "query": "客服外包 团队",
        },
        {
            "title": "深圳市某独立站电商有限公司",
            "url": "https://example.com/demo/company/10",
            "snippet": "主营 Shopify 独立站与 DTC 品牌出海，正在招聘客服，计划扩张东南亚市场。",
            "author": "",
            "published_at": _days_ago(3, now),
            "source": "cn_directories",
            "query": "深圳 跨境电商 公司 名单",
            "kind": "company",
        },
        {
            "title": "How do you handle customer service at night?",
            "url": "https://example.com/demo/reddit/11",
            "snippet": "We're a small DTC brand and support volume is growing. Curious how other teams handle customer service at night without hiring a full shift.",
            "author": "small_store_ops",
            "published_at": _days_ago(15, now),
            "source": "reddit",
            "query": "how to handle customer service at night",
        },
        {
            "title": "客服机器人好用吗？分享下我们的踩坑经历",
            "url": "https://example.com/demo/xiaohongshu/12",
            "snippet": "聊聊我们使用客服机器人的经验，踩过的一些坑，以及人工客服和 AI 客服如何配合。",
            "author": "运营小周",
            "published_at": _days_ago(30, now),
            "source": "xiaohongshu",
            "query": "客服机器人 好用吗",
        },
    ]

    data = {"version": 1, "leads": []}
    result = ingest_records(data["leads"], records, config, now=now)
    by_url = {lead["url"]: lead for lead in data["leads"]}

    # Synthetic query history so the demo dashboard shows search coverage.
    history = {"version": 1, "queries": {}}
    for record in records:
        mark_query_done(history, query=record.get("query"), results=1)

    def lead_for(path_part: str) -> dict[str, Any] | None:
        for url, lead in by_url.items():
            if path_part in url:
                return lead
        return None

    annotations = [
        ("zhihu/1", "qualified", "high", "明确求推荐，预算、夜间场景和多语言需求都很清楚。", "你好小陈，看到你在找适合 Shopify 独立站的 AI 客服，预算每月 500 内，还要覆盖夜间。我们可以按这个场景给你做一个 7 天试用对比，重点看夜间自动回复和多语言效果。方便的话我先把配置清单发你？"),
        ("xiaohongshu/2", "qualified", "high", "明确在找客服机器人，人工成本高、夜间无人接待的痛点具体。", "你好 Mia，看到你提到人工客服成本高、夜间咨询接不住。我们做面向独立站的 AI 客服，想先确认一下：你现在每天大概有多少条夜间咨询？如果方便，我可以发你一个按这个量级估算的方案。"),
        ("reddit/3", "qualified", "medium", "正在找 Gorgias 替代品，给出了预算和使用场景。", "Hi — saw your post about replacing Gorgias for a small DTC store. We help Shopify stores cover after-hours chats with AI. Happy to share a short comparison based on your ~$100/mo budget and current volume, no call needed."),
        ("x/4", "qualified", "medium", "明确需要 24/7 客服覆盖，正在比较 AI 客服方案。", "Hi Anna — saw you're looking for 24/7 customer service coverage without a night shift. We work with DTC brands on Shopify. I can send a short breakdown of what AI can handle vs. when a human should step in — would that be useful?"),
        ("douyin/13", "qualified", "medium", "独立站卖家明确求推荐 AI 客服，夜间无人回复、预算和工具需求具体。", "你好阿凯，看到你说独立站夜间客服接不住，预算每月 500 内。可以先按每天夜间咨询量，把订单、物流、退换货这些高频问题分成能自动回复和必须转人工两类，再判断 AI 客服能覆盖多少。需要的话我发你一个简单的估算表。"),
        ("kuaishou/14", "qualified", "medium", "快手小店店主明确求推荐客服机器人，咨询量上升且人工客服成本高。", "你好阿芳，看到你的快手小店咨询变多、人工客服成本高。建议先整理最近一周咨询最多的 20 个问题；如果大多是发货、物流、退换货等重复问题，客服机器人通常可以先承接这一部分，复杂问题再转人工。需要的话我可以帮你按常见问题清单梳理。"),
        ("upwork/5", "qualified", "high", "公开项目需求，预算明确，属于高意向采购。", "Hi — I saw your project to set up AI customer service for a Shopify store. We've done similar multilingual, after-hours setups. I can share a short implementation plan and a fixed quote for the $500 scope. Would you like me to send it over?"),
        ("zhihu/6", "qualified", "medium", "明确在找 Zendesk 平替，对价格敏感，适合小团队方案。", "你好阿杰，看到你想给 5 人小团队换掉 Zendesk，重点看自动回复和中英文支持。我们可以先按你的常见问题量做一个对比，看看哪些问题适合交给 AI、哪些保留人工。需要的话我发你一份。"),
        ("linkedin/7", "maybe", "medium", "在扩招客服团队，可能正在评估工具，但原文没有直接询问采购。", ""),
        ("wechat/8", "reject", "low", "行业趋势文章，不是潜在客户在表达需求。", ""),
        ("xiaohongshu/9", "maybe", "medium", "在找客服外包团队，也可能接受 AI 客服工具，需先确认预算与方式。", ""),
        ("company/10", "maybe", "medium", "公司画像匹配，正在招聘客服并计划扩张，但尚未明确采购需求。", ""),
        ("reddit/11", "maybe", "low", "在讨论夜间客服做法，有痛点但未明确找工具或服务。", ""),
        ("xiaohongshu/12", "reject", "low", "经验分享内容，没有明确购买/求助意图。", ""),
    ]

    for part, verdict, urgency, reason, reply in annotations:
        lead = lead_for(part)
        if not lead:
            continue
        annotate_lead(
            lead,
            config,
            verdict=verdict,
            urgency=urgency,
            reason=reason,
            reply=reply or None,
            reviewer="demo",
            now=now,
        )

    # Template drafts for leads that do not have a reviewed reply.
    for lead in sort_leads(data["leads"]):
        if (lead.get("review") or {}).get("verdict") != "reject" and not (lead.get("review") or {}).get("reply"):
            apply_draft(lead, config)

    # A small pipeline state to make the dashboard feel real.
    status_updates = {
        "zhihu/1": "contacted",
        "xiaohongshu/2": "contacted",
        "reddit/3": "reviewing",
        "x/4": "new",
        "upwork/5": "contacted",
    }
    for part, status in status_updates.items():
        lead = lead_for(part)
        if lead:
            update_lead_fields(lead, config, status=status, now=now)

    ws.save_leads(data)
    ws.save_history(history)

    stats = lead_stats(data["leads"], history=history)
    generated_at = now_iso()
    markdown = render_markdown(data["leads"], config, stats, generated_at=generated_at, limit=20)
    html = render_dashboard(data["leads"], config, stats, generated_at=generated_at, serve=False)
    md_path = ws.exports_dir / "demo-report.md"
    html_path = ws.exports_dir / "demo-report.html"
    csv_path = ws.exports_dir / "demo-leads.csv"
    _write_text(md_path, markdown)
    _write_text(html_path, html)
    export_csv(sort_leads(data["leads"]), csv_path)

    return {
        "demo": True,
        "home": str(ws.home),
        "records": len(records),
        "added": result["added"],
        "updated": result["updated"],
        "errors": result["error_count"],
        "markdown": str(md_path),
        "html": str(html_path),
        "csv": str(csv_path),
        "stats": stats,
    }
