"""Command line interface for Demand Radar."""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from . import constants as C
from .config import (
    ConfigError,
    build_config_from_values,
    demo_config,
    load_config,
    normalize_config,
    save_config,
    validate_config,
)
from .demo import DemoError, run_demo
from .enrich import enrich_leads
from .leads import (
    annotate_lead,
    apply_contacts,
    find_lead,
    ingest_records,
    lead_contact_summary,
    lead_public_dict,
    lead_stats,
    sort_leads,
    stats_lines,
    update_lead_fields,
)
from .outreach import apply_draft
from .planner import (
    PlannerError,
    build_plan,
    mark_done_for_record,
    mark_query_done,
    normalize_channel_list,
    register_plan,
    validate_mode,
)
from .reports import (
    ReportError,
    export_leads,
    render_dashboard,
    render_markdown,
)
from .server import run_server
from .store import Workspace
from .utils import (
    canonical_source,
    display_date,
    now_iso,
    now_utc,
    parse_datetime,
    query_id,
    split_list,
)


class CliError(Exception):
    pass


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def _resolve_home(args: argparse.Namespace) -> str:
    if getattr(args, "home", None):
        return args.home
    if getattr(args, "command", "") == "demo":
        return ".demandradar-demo"
    return os.environ.get("DEMANDRADAR_HOME") or ".demandradar"


def _workspace(args: argparse.Namespace, *, ensure: bool = False) -> Workspace:
    ws = Workspace(_resolve_home(args))
    if ensure:
        ws.ensure()
    return ws


def _print_json(data: Any) -> None:
    sys.stdout.write(json.dumps(data, ensure_ascii=False, indent=2, default=str) + "\n")


def _load_config_for(ws: Workspace, *, mode: str | None = None, warnings: bool = False) -> dict[str, Any]:
    config = load_config(ws.home, required=True)
    warn_list = validate_config(config, mode=mode)
    if warnings:
        for warning in warn_list:
            print("提示：" + warning, file=sys.stderr)
    return config


def _load_json_input(text: str, fmt: str) -> list[dict[str, Any]]:
    fmt = (fmt or "auto").lower()
    if fmt == "auto":
        try:
            data = json.loads(text)
            return _coerce_json_records(data)
        except json.JSONDecodeError:
            pass
        # JSONL
        records: list[dict[str, Any]] = []
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                records = []
                break
            if isinstance(item, dict):
                records.append(item)
            elif isinstance(item, list):
                records.extend(x for x in item if isinstance(x, dict))
            else:
                records = []
                break
        if records:
            return records
        return _parse_csv_text(text)
    if fmt == "json":
        try:
            return _coerce_json_records(json.loads(text))
        except json.JSONDecodeError as exc:
            raise CliError(f"JSON 解析失败：{exc}") from exc
    if fmt == "jsonl":
        records = []
        for lineno, line in enumerate(text.splitlines(), start=1):
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError as exc:
                raise CliError(f"JSONL 第 {lineno} 行解析失败：{exc}") from exc
            if isinstance(item, dict):
                records.append(item)
            elif isinstance(item, list):
                records.extend(x for x in item if isinstance(x, dict))
        return records
    if fmt == "csv":
        return _parse_csv_text(text)
    raise CliError("format 只支持 auto / json / jsonl / csv。")


def _coerce_json_records(data: Any) -> list[dict[str, Any]]:
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    if isinstance(data, dict):
        for key in ("leads", "results", "items", "data"):
            if isinstance(data.get(key), list):
                return [item for item in data[key] if isinstance(item, dict)]
        # A single record is also accepted; a wrapper object with results is handled above.
        if any(k in data for k in ("title", "name", "url", "link", "标题", "链接")):
            return [data]
    raise CliError("导入数据需要是 JSON 数组、JSONL，或包含 leads/results/items 数组的对象。")


_CSV_HEADER_ALIASES = {
    "标题": "title",
    "公司": "title",
    "公司名": "title",
    "标题/公司": "title",
    "名称": "title",
    "链接": "url",
    "官网": "url",
    "url": "url",
    "摘要": "snippet",
    "描述": "snippet",
    "内容": "snippet",
    "作者": "author",
    "作者/联系人": "author",
    "发布时间": "published_at",
    "时间": "published_at",
    "来源": "source",
    "渠道": "source",
    "搜索词": "query",
    "query": "query",
    "类型": "kind",
    "邮箱": "email",
    "电话": "phone",
    "微信": "wechat",
    "备注": "notes",
    "评分依据": "score_reasons",
}


def _parse_csv_text(text: str) -> list[dict[str, Any]]:
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        return []
    records: list[dict[str, Any]] = []
    for row in reader:
        item: dict[str, Any] = {}
        for key, value in row.items():
            if key is None:
                continue
            mapped = _CSV_HEADER_ALIASES.get(str(key).strip(), str(key).strip())
            if mapped in item and item[mapped]:
                item[mapped] = f"{item[mapped]}; {value}"
            else:
                item[mapped] = value
        if any(str(v or "").strip() for v in item.values()):
            records.append(item)
    return records


def _apply_common_filters(leads: list[dict[str, Any]], args: argparse.Namespace, *, exclude_rejected: bool) -> list[dict[str, Any]]:
    out = []
    grades = set(split_list(getattr(args, "grade", "") or ""))
    statuses = set(split_list(getattr(args, "status", "") or ""))
    verdicts = set(split_list(getattr(args, "verdict", "") or ""))
    kinds = set(split_list(getattr(args, "kind", "") or ""))
    source_values = split_list(getattr(args, "source", "") or "")
    sources = {canonical_source(s) for s in source_values}
    min_score = getattr(args, "min_score", None)
    for lead in leads:
        verdict = (lead.get("review") or {}).get("verdict", "unreviewed")
        if exclude_rejected and verdict == "reject":
            continue
        if grades and lead.get("grade", "C") not in grades:
            continue
        if statuses and lead.get("status", "new") not in statuses:
            continue
        if verdicts and verdict not in verdicts:
            continue
        if kinds and lead.get("kind", "demand") not in kinds:
            continue
        if sources and canonical_source(lead.get("source", ""), lead.get("url", "")) not in sources:
            continue
        if min_score is not None and int(lead.get("score", 0) or 0) < int(min_score):
            continue
        out.append(lead)
    return out


def _lead_brief(lead: dict[str, Any], index: int | None = None) -> str:
    prefix = f"{index}. " if index is not None else ""
    title = str(lead.get("title") or "未命名线索")
    return (
        f"{prefix}[{lead.get('grade', 'C')} {lead.get('score', 0)}] {title}\n"
        f"   {lead.get('id', '')} · {C.MODE_LABELS.get(lead.get('kind', 'demand'), '')} · "
        f"{lead.get('source_label') or C.CHANNELS.get(lead.get('source', ''), {}).get('label', lead.get('source', ''))} · "
        f"{C.STATUS_LABELS.get(lead.get('status', 'new'), lead.get('status', ''))} · "
        f"{display_date(lead.get('published_at')) or '日期未知'}\n"
        f"   {lead.get('url', '')}"
    )


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def _review_item(lead: dict[str, Any]) -> dict[str, Any]:
    public = lead_public_dict(lead)
    return {
        "id": public["id"],
        "kind": public["kind"],
        "title": public["title"],
        "url": public["url"],
        "source": public["source"],
        "source_label": public["source_label"],
        "author": public["author"],
        "published_at": public["published_at"],
        "published_date": display_date(public["published_at"]),
        "snippet": public["snippet"][:1400],
        "contacts": public["contacts"],
        "queries": public["queries"],
        "score": public["score"],
        "grade": public["grade"],
        "score_reasons": public["score_reasons"],
        "matched_keywords": public["matched_keywords"],
        "current_review": public["review"],
        "existing_draft": public["draft"],
    }


def _prompt(label: str, default: str = "") -> str:
    suffix = f"（默认：{default}）" if default else ""
    try:
        value = input(f"{label}{suffix}: ").strip()
    except (EOFError, KeyboardInterrupt) as exc:
        raise CliError("初始化已取消。") from exc
    return value or default


# ---------------------------------------------------------------------------
# init / plan
# ---------------------------------------------------------------------------
def cmd_init(args: argparse.Namespace) -> int:
    ws = _workspace(args, ensure=True)
    if ws.config_exists() and not args.force:
        raise CliError(f"配置文件已存在：{ws.config_path}。修改产品画像请加 --force（不会删除线索）。")
    if args.example:
        config = demo_config()
        warnings = validate_config(config)
        save_config(ws.home, config)
        if args.json:
            _print_json({"config_path": str(ws.config_path), "warnings": warnings, "example": True})
        else:
            print(f"已写入示例配置：{ws.config_path}")
            print("提示：示例只用于体验，请用真实产品信息重新运行 init --force。")
        return 0

    values = {
        "product_name": args.product_name or "",
        "product_desc": args.product_desc or "",
        "value_prop": args.value_prop or "",
        "customer_profile": args.customer_profile or "",
        "regions": args.regions or "",
        "languages": args.languages or "zh,en",
        "keywords": args.keywords or "",
        "pain_points": args.pain_points or "",
        "competitors": args.competitors or "",
        "industry_keywords": args.industry_keywords or "",
        "exclude_keywords": args.exclude_keywords or "",
        "channels": args.channels or "",
        "website": args.website or "",
        "sender_name": args.sender_name or "",
        "sender_role": args.sender_role or "",
        "outreach_language": args.outreach_language or "auto",
    }
    missing_required = [
        key for key in ("product_name", "product_desc", "customer_profile", "keywords")
        if not str(values.get(key) or "").strip()
    ]
    interactive = (not args.json) and sys.stdin.isatty() and missing_required
    if interactive:
        print("首次配置：只需要回答几个问题，之后可直接让 Agent 开始全网获客。")
        values["product_name"] = _prompt("1/6 你卖什么产品或服务", values["product_name"])
        values["product_desc"] = _prompt("2/6 用一句话说明它（功能 + 场景）", values["product_desc"])
        values["value_prop"] = _prompt("3/6 核心价值/差异点（可回车跳过）", values["value_prop"])
        values["customer_profile"] = _prompt("4/6 目标客户是谁", values["customer_profile"])
        values["regions"] = _prompt("5/6 目标地区（逗号分隔，可回车跳过）", values["regions"])
        values["keywords"] = _prompt("6/6 客户会用什么关键词搜索（逗号分隔）", values["keywords"])
        values["pain_points"] = _prompt("客户痛点（逗号分隔，可回车跳过）", values["pain_points"])
        values["competitors"] = _prompt("竞品（逗号分隔，可回车跳过）", values["competitors"])
        values["industry_keywords"] = _prompt("目标行业词（company 模式用，可回车跳过）", values["industry_keywords"])
        values["languages"] = _prompt("搜索语言（zh,en）", values["languages"])
        values["channels"] = _prompt("启用渠道（逗号分隔，留空=全部内置渠道）", values["channels"])
        if str(values.get("channels") or "").strip().lower() in {"all", "全部", "*"}:
            values["channels"] = ""

    missing = [
        label for key, label in (
            ("product_name", "product-name（你卖什么）"),
            ("product_desc", "product-desc（产品说明）"),
            ("customer_profile", "customer-profile（卖给谁）"),
            ("keywords", "keywords（客户搜索词）"),
        )
        if not str(values.get(key) or "").strip()
    ]
    if missing:
        raise CliError(
            "非交互模式缺少必填参数：" + "、".join(missing) + "。\n"
            "请带上这些参数重新运行，例如：\n"
            "  demandradar init --product-name \"...\" --product-desc \"...\" "
            "--customer-profile \"...\" --keywords \"关键词1,关键词2\""
        )
    if str(values.get("channels") or "").strip().lower() in {"all", "全部", "*"}:
        values["channels"] = ""
    config = build_config_from_values(
        product_name=values["product_name"],
        product_desc=values["product_desc"],
        value_prop=values["value_prop"],
        customer_profile=values["customer_profile"],
        regions=values["regions"],
        languages=values["languages"],
        keywords=values["keywords"],
        pain_points=values["pain_points"],
        competitors=values["competitors"],
        industry_keywords=values["industry_keywords"],
        exclude_keywords=values["exclude_keywords"],
        channels=values["channels"],
        website=values["website"],
        sender_name=values["sender_name"],
        sender_role=values["sender_role"],
        outreach_language=values["outreach_language"],
    )
    warnings = validate_config(config)
    save_config(ws.home, config)
    if args.json:
        _print_json({"config_path": str(ws.config_path), "warnings": warnings, "config": config})
    else:
        print(f"已写入配置：{ws.config_path}")
        for warning in warnings:
            print("提示：" + warning)
        print("下一步：")
        print("  1) demandradar plan --mode demand --limit 24 --json")
        print("  2) 用 WorkBuddy / DeepSeek Harness 的联网搜索执行这些查询")
        print("  3) 把高相关结果用 add 或 import 入库，再运行 review / report")
    return 0


def cmd_plan(args: argparse.Namespace) -> int:
    ws = _workspace(args, ensure=True)
    mode = validate_mode(args.mode)
    config = _load_config_for(ws, mode=mode, warnings=True)
    channels = normalize_channel_list(split_list(args.channels or ""))
    if args.channels:
        unknown = [c for c in channels if c not in C.CHANNELS]
        if unknown:
            raise CliError("未知渠道：" + ", ".join(unknown) + "。可用渠道见 references/query-playbook.md。")
    angles = split_list(args.angles or "")
    if angles:
        valid = {a["id"] for a in (C.COMPANY_ANGLES if mode == "company" else C.DEMAND_ANGLES)}
        unknown = [a for a in angles if a not in valid]
        if unknown:
            raise CliError("未知角度：" + ", ".join(unknown) + "。可用角度：" + ", ".join(sorted(valid)))
    history = ws.load_history()
    plan = build_plan(
        config,
        mode,
        limit=args.limit,
        channels=channels or None,
        angles=angles or None,
        exclude_done=args.exclude_done,
        history=history,
    )
    plan["home"] = str(ws.home)
    ws.save_plan(plan)
    register_plan(history, plan)
    ws.save_history(history)

    if args.json:
        _print_json(plan)
        return 0
    print(f"搜索计划已生成：{plan['mode']} / 选中 {plan['selected_count']} 条 / 候选 {plan['candidate_count']} 条")
    if not plan["queries"]:
        print("没有可用查询（可能都已完成）。可去掉 --exclude-done 或提高 --limit。")
        return 0
    for i, item in enumerate(plan["queries"], start=1):
        print(f"{i}. [{item['id']}] ({item['channel_label']} / {item['angle_label']} / {item['language']}) {item['query']}")
    print("\n" + plan["tip"])
    return 0


# ---------------------------------------------------------------------------
# add / import / list / show
# ---------------------------------------------------------------------------
def _contact_values(values: list[str] | None) -> list[str]:
    out: list[str] = []
    for value in values or []:
        out.extend(split_list(value))
    return out


def cmd_add(args: argparse.Namespace) -> int:
    ws = _workspace(args, ensure=True)
    config = _load_config_for(ws)
    data = ws.load_leads()
    history = ws.load_history()
    record: dict[str, Any] = {
        "title": args.title,
        "url": args.url,
        "snippet": args.snippet or "",
        "author": args.author or "",
        "author_url": args.author_url or "",
        "published_at": args.published_at or "",
        "source": args.source or "",
        "query": args.query or "",
        "query_id": args.query_id or "",
        "kind": args.kind or "demand",
        "notes": args.note or "",
    }
    for key, values in (
        ("emails", _contact_values(args.email)),
        ("phones", _contact_values(args.phone)),
        ("wechat", _contact_values(args.wechat)),
        ("telegram", _contact_values(args.telegram)),
        ("whatsapp", _contact_values(args.whatsapp)),
    ):
        if values:
            record[key] = values
    result = ingest_records(data["leads"], [record], config)
    if result["errors"]:
        raise CliError("线索入库失败：" + result["errors"][0]["error"])
    mark_done_for_record(history, record)
    ws.save_leads(data)
    ws.save_history(history)
    lead = data["leads"][-1] if result["added"] else find_lead(data["leads"], result["ids"][0])
    if lead is None:
        raise CliError("线索入库后找不到记录。")
    public = lead_public_dict(lead)
    if args.json:
        _print_json({"action": "added" if result["added"] else "updated", "lead": public})
    else:
        action = "已新增" if result["added"] else "已更新（去重合并）"
        print(f"{action} [{public['grade']} {public['score']}] {public['title']}")
        print(f"  ID：{public['id']}")
        print(f"  来源：{public['source_label']} · {display_date(public['published_at']) or '日期未知'}")
        if public["score_reasons"]:
            print("  评分依据：" + "；".join(public["score_reasons"]))
        print("  联系方式：" + lead_contact_summary(lead))
    return 0


def cmd_import(args: argparse.Namespace) -> int:
    if bool(args.file) == bool(args.stdin):
        raise CliError("请提供 --file 或 --stdin 其中之一。")
    ws = _workspace(args, ensure=True)
    config = _load_config_for(ws)
    if args.stdin:
        stream = getattr(sys.stdin, "buffer", None)
        if stream is not None:
            text = stream.read().decode("utf-8-sig")
        else:
            text = sys.stdin.read()
        fmt = args.format or "auto"
        source_name = "stdin"
    else:
        path = Path(args.file).expanduser()
        if not path.exists():
            raise CliError(f"文件不存在：{path}")
        text = path.read_text(encoding="utf-8-sig")
        fmt = args.format or "auto"
        if fmt == "auto":
            suffix = path.suffix.lower()
            if suffix == ".csv":
                fmt = "csv"
            elif suffix == ".json":
                fmt = "json"
            elif suffix in {".jsonl", ".ndjson"}:
                fmt = "jsonl"
        source_name = str(path)
    records = _load_json_input(text, fmt)
    if not records:
        raise CliError("没有读到可导入的线索记录。")

    data = ws.load_leads()
    history = ws.load_history()
    result = ingest_records(data["leads"], records, config)
    # Only a successfully parsed/imported record proves that its query ran.
    # Invalid rows must not exclude that query from future plans.
    for index in result.get("succeeded_indices", []):
        record = records[index]
        if isinstance(record, dict):
            mark_done_for_record(history, record)
    ws.save_leads(data)
    ws.save_history(history)

    summary = {
        "source": source_name,
        "records": len(records),
        "added": result["added"],
        "updated": result["updated"],
        "skipped": result["skipped"],
        "error_count": result["error_count"],
        "errors": result["errors"],
        "items": result["items"][:50],
    }
    if args.json:
        _print_json(summary)
    else:
        print(f"导入完成：新增 {result['added']}，合并更新 {result['updated']}，失败 {result['error_count']}（共 {len(records)} 条）")
        for item in result["items"][:8]:
            print(f"  {item['id']} [{item['grade']} {item['score']}] {item['title']}")
        if result["items"][:8] and len(result["items"]) > 8:
            print(f"  ……其余 {len(result['items']) - 8} 条已入库，用 list 查看")
        if result["error_count"]:
            print("部分失败示例：")
            for err in result["errors"][:5]:
                print(f"  第 {err['index'] + 1} 条：{err['error']}")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    ws = _workspace(args)
    data = ws.load_leads()
    leads = _apply_common_filters(
        data.get("leads") or [],
        args,
        exclude_rejected=bool(getattr(args, "exclude_rejected", False)),
    )
    leads = sort_leads(leads)
    total = len(leads)
    limit = int(args.limit)
    shown = leads if limit <= 0 else leads[:limit]
    if args.json:
        _print_json({
            "total": total,
            "shown": len(shown),
            "leads": [lead_public_dict(lead) for lead in shown],
        })
        return 0
    if not shown:
        print("没有匹配的线索。先运行 plan + 联网搜索 + import/add。")
        return 0
    for index, lead in enumerate(shown, start=1):
        print(_lead_brief(lead, index=index))
    if total > len(shown):
        print(f"\n共 {total} 条匹配，当前显示 {len(shown)} 条；提高 --limit 或传 --limit 0 查看全部。")
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    ws = _workspace(args)
    data = ws.load_leads()
    lead = find_lead(data.get("leads") or [], args.id)
    if lead is None:
        raise CliError(f"找不到线索：{args.id}")
    public = lead_public_dict(lead)
    if args.json:
        _print_json(public)
        return 0
    print(f"{public['title']}")
    print(f"ID：{public['id']} · 评分 {public['score']}（{public['grade']} 级）· 状态 {C.STATUS_LABELS.get(public['status'], public['status'])}")
    print(f"来源：{public['source_label']} · {display_date(public['published_at']) or '日期未知'} · 作者 {public['author'] or '未知'}")
    print(f"链接：{public['url']}")
    print(f"类型：{C.MODE_LABELS.get(public['kind'], public['kind'])}")
    if public["snippet"]:
        print(f"摘要：{public['snippet']}")
    if public["score_reasons"]:
        print("评分依据：" + "；".join(public["score_reasons"]))
    print("联系方式：" + lead_contact_summary(lead))
    review = public["review"]
    if review["verdict"] != "unreviewed":
        print(f"语义复核：{C.VERDICT_LABELS.get(review['verdict'], review['verdict'])} · 紧急度 {C.URGENCY_LABELS.get(review['urgency'], review['urgency'])}")
        if review["reason"]:
            print("复核理由：" + review["reason"])
    reply = public["reply"] or public["draft"]
    if reply:
        print("建议回复：" + reply)
    if public["notes"]:
        print("备注：" + public["notes"])
    if public["queries"]:
        print("搜索词：" + " | ".join(public["queries"]))
    return 0


# ---------------------------------------------------------------------------
# score / review / annotate / draft / enrich / contact / update
# ---------------------------------------------------------------------------
def cmd_score(args: argparse.Namespace) -> int:
    ws = _workspace(args, ensure=True)
    config = _load_config_for(ws)
    data = ws.load_leads()
    leads = data.get("leads") or []
    if args.id:
        target = find_lead(leads, args.id)
        if target is None:
            raise CliError(f"找不到线索：{args.id}")
        targets = [target]
    else:
        targets = leads
    from .scoring import score_lead

    now = now_utc()
    for lead in targets:
        score_lead(lead, config, now=now)
    ws.save_leads(data)
    by_grade = {g: 0 for g in ("A", "B", "C")}
    for lead in targets:
        by_grade[lead.get("grade", "C")] = by_grade.get(lead.get("grade", "C"), 0) + 1
    if args.json:
        _print_json({"rescored": len(targets), "by_grade": by_grade})
    else:
        print(f"已重新评分 {len(targets)} 条：A {by_grade['A']} / B {by_grade['B']} / C {by_grade['C']}")
    return 0


def cmd_review(args: argparse.Namespace) -> int:
    ws = _workspace(args)
    config = _load_config_for(ws)
    data = ws.load_leads()
    leads = data.get("leads") or []
    if args.id:
        wanted = set(args.id)
        candidates = [l for l in leads if l.get("id") in wanted]
    else:
        candidates = []
        for lead in leads:
            verdict = (lead.get("review") or {}).get("verdict", "unreviewed")
            if lead.get("status") in {"ignored", "won"}:
                continue
            if verdict == "reject":
                continue
            if verdict != "unreviewed" and not args.include_reviewed:
                continue
            candidates.append(lead)
    candidates = sort_leads(candidates)
    candidates = candidates[: max(0, int(args.limit))]
    target = config.get("target") or {}
    product = config.get("product") or {}
    bundle = {
        "product": {
            "name": product.get("name", ""),
            "description": product.get("description", ""),
            "value_proposition": product.get("value_proposition", ""),
            "customer_profile": target.get("customer_profile", ""),
            "regions": target.get("regions", []),
            "languages": target.get("languages", []),
        },
        "review_guide": [
            "逐条判断：这是一个真实的人/公司在表达对产品的需求，还是仅仅在讨论行业、发广告、求职或分享经验？",
            "qualified：原文有明确求助、求推荐、询价、采购、外包、替换等证据；maybe：有相关痛点或信号但购买意图不明确；reject：教程、广告、招聘广告（除非你卖招聘/外包服务）、新闻、经验分享。",
            "不要只凭关键词；注意发布时间、地区、预算、语言、问题是否已经解决，以及是否同一人重复出现。",
            "不要编造联系方式、预算或公司信息。需要更多上下文时，用宿主 web_fetch 打开原帖/主页；不要绕过登录或付费墙。",
            "复核后逐条运行 annotate 保存 verdict、reason、urgency；qualified 的线索请写一条具体、不群发的回复。回复不会自动发送。",
        ],
        "annotate_command": "demandradar annotate --id <ID> --verdict qualified --urgency high --reason \"...\" --reply \"...\"",
        "count": len(candidates),
        "leads": [_review_item(lead) for lead in candidates],
    }
    if args.json:
        _print_json(bundle)
        return 0
    print("复核指南：")
    for line in bundle["review_guide"]:
        print("  - " + line)
    if not candidates:
        print("没有待复核的线索。可加 --include-reviewed 或先运行 plan + 导入。")
        return 0
    print(f"\n待复核 {len(candidates)} 条（按评分排序）：")
    for lead in candidates:
        print(f"- [{lead.get('id')}] [{lead.get('grade')} {lead.get('score')}] {lead.get('title')}")
        print(f"  {lead.get('url')}")
    print("\n保存示例：" + bundle["annotate_command"])
    return 0


def cmd_annotate(args: argparse.Namespace) -> int:
    ws = _workspace(args, ensure=True)
    config = _load_config_for(ws)
    data = ws.load_leads()
    lead = find_lead(data.get("leads") or [], args.id)
    if lead is None:
        raise CliError(f"找不到线索：{args.id}")
    annotate_lead(
        lead,
        config,
        verdict=args.verdict,
        reason=args.reason,
        urgency=args.urgency,
        reply=args.reply if args.reply is not None else None,
        reviewer=args.reviewer,
    )
    ws.save_leads(data)
    public = lead_public_dict(lead)
    if args.json:
        _print_json({"id": public["id"], "review": public["review"], "score": public["score"], "grade": public["grade"], "status": public["status"]})
    else:
        review = public["review"]
        print(f"已保存复核：{public['id']} → {C.VERDICT_LABELS.get(review['verdict'], review['verdict'])}（紧急度 {C.URGENCY_LABELS.get(review['urgency'], review['urgency'])}）")
        if review["reason"]:
            print("理由：" + review["reason"])
    return 0


def cmd_draft(args: argparse.Namespace) -> int:
    ws = _workspace(args, ensure=True)
    config = _load_config_for(ws)
    data = ws.load_leads()
    leads = data.get("leads") or []
    if args.id:
        wanted = set(args.id)
        missing = sorted(wanted - {str(l.get("id")) for l in leads})
        if missing:
            raise CliError("找不到线索：" + ", ".join(missing))
        targets = [l for l in leads if l.get("id") in wanted]
    else:
        targets = [
            l for l in sort_leads(leads)
            if (l.get("review") or {}).get("verdict") != "reject"
            and l.get("status") not in {"ignored", "won"}
        ][: max(0, int(args.top))]
    for lead in targets:
        apply_draft(lead, config)
    ws.save_leads(data)
    items = [
        {
            "id": l.get("id"),
            "title": l.get("title"),
            "language": l.get("draft_language"),
            "draft": l.get("draft"),
        }
        for l in targets
    ]
    if args.json:
        _print_json({"generated": len(items), "items": items})
    else:
        print(f"已生成 {len(items)} 条模板草稿（不会自动发送；请复核后再用）：")
        for item in items:
            print(f"- [{item['id']}] {item['title']} ({item['language']})")
            print("  " + str(item["draft"] or ""))
    return 0


def cmd_enrich(args: argparse.Namespace) -> int:
    ws = _workspace(args, ensure=True)
    config = _load_config_for(ws)
    data = ws.load_leads()
    if args.id:
        missing = sorted(set(args.id) - {str(l.get("id")) for l in (data.get("leads") or [])})
        if missing:
            raise CliError("找不到线索：" + ", ".join(missing))
    results = enrich_leads(
        data.get("leads") or [],
        config,
        ids=args.id,
        limit=max(1, int(args.limit)),
        force=args.force,
    )
    ws.save_leads(data)
    if args.json:
        _print_json({"fetched": len(results), "results": results})
    else:
        if not results:
            print("没有需要抓取的线索（可能已有联系方式、刚抓取过，或都被 robots.txt 禁止）。可用 --force 重试。")
        else:
            print(f"已尝试抓取 {len(results)} 个公开页面：")
            for item in results:
                print(f"- [{item['id']}] {item.get('status')} · {item.get('title')}")
                if item.get("note"):
                    print("  " + str(item["note"]))
    return 0


def cmd_contact(args: argparse.Namespace) -> int:
    ws = _workspace(args, ensure=True)
    config = _load_config_for(ws)
    data = ws.load_leads()
    lead = find_lead(data.get("leads") or [], args.id)
    if lead is None:
        raise CliError(f"找不到线索：{args.id}")
    contacts: dict[str, list[str]] = {}
    for key, values in (
        ("emails", args.email),
        ("phones", args.phone),
        ("wechat", args.wechat),
        ("telegram", args.telegram),
        ("whatsapp", args.whatsapp),
    ):
        vals = _contact_values(values)
        if vals:
            contacts[key] = vals
    if not contacts:
        raise CliError("至少提供一个 --email / --phone / --wechat / --telegram / --whatsapp。")
    apply_contacts(lead, contacts, config)
    ws.save_leads(data)
    if args.json:
        _print_json({"id": lead["id"], "contacts": lead.get("contacts"), "score": lead.get("score"), "grade": lead.get("grade")})
    else:
        print(f"已补充联系方式：{lead['id']} · 当前评分 {lead.get('score')}（{lead.get('grade')} 级）")
        print(lead_contact_summary(lead))
    return 0


def cmd_update(args: argparse.Namespace) -> int:
    ws = _workspace(args, ensure=True)
    config = _load_config_for(ws)
    data = ws.load_leads()
    lead = find_lead(data.get("leads") or [], args.id)
    if lead is None:
        raise CliError(f"找不到线索：{args.id}")
    if args.status is None and args.note is None and args.append_note is None:
        raise CliError("至少提供 --status / --note / --append-note 之一。")
    update_lead_fields(
        lead,
        config,
        status=args.status,
        notes=args.note,
        append_note=args.append_note,
    )
    ws.save_leads(data)
    if args.json:
        _print_json({"id": lead.get("id"), "status": lead.get("status"), "notes": lead.get("notes")})
    else:
        print(f"已更新 {lead.get('id')}：状态 {C.STATUS_LABELS.get(lead.get('status'), lead.get('status'))}")
        if lead.get("notes"):
            print("备注：" + lead.get("notes", ""))
    return 0


# ---------------------------------------------------------------------------
# export / report / serve / stats / mark-query / demo
# ---------------------------------------------------------------------------
def cmd_export(args: argparse.Namespace) -> int:
    ws = _workspace(args, ensure=True)
    data = ws.load_leads()
    leads = _apply_common_filters(
        data.get("leads") or [],
        args,
        exclude_rejected=not args.include_rejected,
    )
    leads = sort_leads(leads)
    fmt = args.format.lower()
    ext = {"csv": "csv", "json": "json", "xlsx": "xlsx"}[fmt]
    if args.output:
        path = Path(args.output).expanduser()
    else:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        path = ws.exports_dir / f"demand-radar-{stamp}.{ext}"
    count = export_leads(leads, path, fmt)
    if args.json:
        _print_json({"format": fmt, "count": count, "output": str(path)})
    else:
        print(f"已导出 {count} 条线索到：{path}")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    ws = _workspace(args, ensure=True)
    config = _load_config_for(ws, warnings=True)
    data = ws.load_leads()
    history = ws.load_history()
    leads = _apply_common_filters(
        data.get("leads") or [],
        args,
        exclude_rejected=not args.include_rejected,
    )
    leads = sort_leads(leads)
    stats = lead_stats(leads, history=history)
    generated_at = now_iso()
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    written: dict[str, str] = {}
    if args.format in {"both", "md"}:
        markdown = render_markdown(leads, config, stats, generated_at=generated_at, limit=args.limit, include_rejected=True)
        md_path = ws.exports_dir / f"demand-radar-{stamp}.md"
        latest_md = ws.exports_dir / "latest.md"
        _write_text(md_path, markdown)
        _write_text(latest_md, markdown)
        written["markdown"] = str(md_path)
        written["latest_markdown"] = str(latest_md)
    if args.format in {"both", "html"}:
        html = render_dashboard(leads, config, stats, generated_at=generated_at, serve=False)
        html_path = ws.exports_dir / f"demand-radar-{stamp}.html"
        latest_html = ws.exports_dir / "latest.html"
        _write_text(html_path, html)
        _write_text(latest_html, html)
        written["html"] = str(html_path)
        written["latest_html"] = str(latest_html)
    if args.json:
        _print_json({"count": len(leads), "stats": stats, "files": written})
    else:
        print(f"已生成报告（{len(leads)} 条线索）：")
        for key, path in written.items():
            if not key.startswith("latest_"):
                print(f"  {key}: {path}")
        for line in stats_lines(stats):
            print("  " + line)
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    ws = _workspace(args, ensure=True)
    config = _load_config_for(ws)
    if args.host not in {"127.0.0.1", "localhost", "::1"}:
        print("警告：你正在把无鉴权的本地看板绑定到非本机地址，请确认网络环境安全。", file=sys.stderr)
    try:
        run_server(ws, config, host=args.host, port=args.port, open_browser=args.open_browser)
    except OSError as exc:
        raise CliError(f"看板启动失败：{exc}") from exc
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    ws = _workspace(args)
    data = ws.load_leads()
    history = ws.load_history()
    stats = lead_stats(data.get("leads") or [], history=history)
    if args.json:
        _print_json(stats)
    else:
        for line in stats_lines(stats):
            print(line)
        if stats.get("top_sources"):
            print("主要来源：")
            for item in stats["top_sources"]:
                print(f"  {item['label']}: {item['count']}")
    return 0


def cmd_mark_query(args: argparse.Namespace) -> int:
    ws = _workspace(args, ensure=True)
    history = ws.load_history()
    if not args.query_id and not args.query:
        raise CliError("请提供 --query-id 或 --query。")
    entry = mark_query_done(history, qid=args.query_id, query=args.query, results=args.results)
    ws.save_history(history)
    if args.json:
        _print_json(entry)
    else:
        q = entry.get("query") or "(未记录 query 文本)"
        print(f"已标记查询完成：{q} · 结果数 {entry.get('results', 0)}")
    return 0


def cmd_demo(args: argparse.Namespace) -> int:
    ws = _workspace(args, ensure=True)
    try:
        info = run_demo(ws, force=args.force)
    except DemoError as exc:
        raise CliError(str(exc)) from exc
    if args.json:
        _print_json(info)
    else:
        print("演示数据（全部为合成示例，不代表真实个人/公司）：")
        print(f"  数据目录：{info['home']}")
        print(f"  合成线索：{info['records']} 条，新增 {info['added']} 条")
        print(f"  Markdown：{info['markdown']}")
        print(f"  看板 HTML：{info['html']}")
        print(f"  CSV：{info['csv']}")
        print("  直接双击 HTML 即可查看；也可运行 serve 启动可写回状态的看板。")
    return 0


# ---------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------
def _common_parent() -> argparse.ArgumentParser:
    parent = argparse.ArgumentParser(add_help=False)
    parent.add_argument(
        "--home",
        default=None,
        help="工作区目录（默认 .demandradar；demo 默认 .demandradar-demo）。",
    )
    return parent


def build_parser() -> argparse.ArgumentParser:
    common = _common_parent()
    parser = argparse.ArgumentParser(
        prog="demandradar",
        description="需求雷达 · 全网获客：用 WorkBuddy / DeepSeek Harness 的联网搜索找需求信号，脚本负责入库、评分、联系方式与看板。",
    )
    parser.add_argument("--version", action="version", version=f"demand-radar {C.VERSION}")
    sub = parser.add_subparsers(dest="command", required=True)

    # init
    p = sub.add_parser("init", parents=[common], help="创建产品画像与配置")
    p.add_argument("--product-name", default=None)
    p.add_argument("--product-desc", default=None)
    p.add_argument("--value-prop", default=None)
    p.add_argument("--customer-profile", default=None)
    p.add_argument("--regions", default=None)
    p.add_argument("--languages", default=None)
    p.add_argument("--keywords", default=None)
    p.add_argument("--pain-points", default=None)
    p.add_argument("--competitors", default=None)
    p.add_argument("--industry-keywords", default=None)
    p.add_argument("--exclude-keywords", default=None)
    p.add_argument("--channels", default=None)
    p.add_argument("--website", default=None)
    p.add_argument("--sender-name", default=None)
    p.add_argument("--sender-role", default=None)
    p.add_argument("--outreach-language", default=None)
    p.add_argument("--force", action="store_true", help="覆盖已有配置（不删除线索）。")
    p.add_argument("--example", action="store_true", help="写入示例配置，仅用于体验。")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_init)

    # plan
    p = sub.add_parser("plan", parents=[common], help="生成全渠道搜索计划")
    p.add_argument("--mode", choices=C.KINDS, default="demand", help="demand=需求信号；company=目标公司。")
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--channels", default=None, help="逗号分隔的渠道 ID；留空=配置允许的全部渠道。")
    p.add_argument("--angles", default=None, help="逗号分隔的角度 ID；留空=该模式全部角度。")
    p.add_argument("--exclude-done", action="store_true", help="排除已经标记完成的查询。")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_plan)

    # add
    p = sub.add_parser("add", parents=[common], help="新增一条线索（可自动去重/合并）")
    p.add_argument("--title", required=True)
    p.add_argument("--url", required=True)
    p.add_argument("--snippet", default="")
    p.add_argument("--author", default="")
    p.add_argument("--author-url", default="")
    p.add_argument("--published-at", "--date", dest="published_at", default="")
    p.add_argument("--source", default="", help="如 zhihu / xiaohongshu / reddit / x / upwork / web；默认从 URL 自动识别。")
    p.add_argument("--query", default="", help="产生这条线索的搜索词。")
    p.add_argument("--query-id", default="", help="plan 输出中的 query id。")
    p.add_argument("--kind", choices=C.KINDS, default="demand")
    p.add_argument("--note", default="")
    for name in ("email", "phone", "wechat", "telegram", "whatsapp"):
        p.add_argument("--" + name, action="append", default=[])
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_add)

    # import
    p = sub.add_parser("import", parents=[common], help="批量导入 JSON / JSONL / CSV")
    p.add_argument("--file", default=None)
    p.add_argument("--stdin", action="store_true")
    p.add_argument("--format", choices=["auto", "json", "jsonl", "csv"], default="auto")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_import)

    # list
    p = sub.add_parser("list", parents=[common], help="筛选查看线索")
    p.add_argument("--grade", default=None, help="A/B/C，可用逗号。")
    p.add_argument("--status", default=None, help="new/reviewing/contacted/replied/qualified/won/ignored。")
    p.add_argument("--verdict", default=None, help="unreviewed/qualified/maybe/reject。")
    p.add_argument("--kind", default=None, help="demand/company。")
    p.add_argument("--source", default=None)
    p.add_argument("--min-score", type=int, default=None)
    p.add_argument("--limit", type=int, default=20, help="默认 20；0 表示全部。")
    p.add_argument("--exclude-rejected", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_list)

    # show
    p = sub.add_parser("show", parents=[common], help="查看一条线索的完整信息")
    p.add_argument("--id", required=True)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_show)

    # score
    p = sub.add_parser("score", parents=[common], help="按当前配置重新评分")
    p.add_argument("--id", default=None)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_score)

    # review
    p = sub.add_parser("review", parents=[common], help="输出待复核线索包，供宿主 Agent 语义判断")
    p.add_argument("--limit", type=int, default=12)
    p.add_argument("--id", action="append", default=[], help="指定线索 ID，可重复。")
    p.add_argument("--include-reviewed", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_review)

    # annotate
    p = sub.add_parser("annotate", parents=[common], help="保存 Agent 的语义复核与回复草稿")
    p.add_argument("--id", required=True)
    p.add_argument("--verdict", required=True, choices=["qualified", "maybe", "reject"])
    p.add_argument("--reason", required=True)
    p.add_argument("--urgency", choices=C.URGENCY_LEVELS, default="unknown")
    p.add_argument("--reply", default=None)
    p.add_argument("--reviewer", default="host-agent")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_annotate)

    # draft
    p = sub.add_parser("draft", parents=[common], help="生成模板回复（不会发送）")
    p.add_argument("--id", action="append", default=[])
    p.add_argument("--top", type=int, default=10)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_draft)

    # enrich
    p = sub.add_parser("enrich", parents=[common], help="读取公开页面并提取公开联系方式")
    p.add_argument("--id", action="append", default=[])
    p.add_argument("--limit", type=int, default=3)
    p.add_argument("--force", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_enrich)

    # contact
    p = sub.add_parser("contact", parents=[common], help="手工补充从公开页面看到的联系方式")
    p.add_argument("--id", required=True)
    for name in ("email", "phone", "wechat", "telegram", "whatsapp"):
        p.add_argument("--" + name, action="append", default=[])
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_contact)

    # update
    p = sub.add_parser("update", parents=[common], help="更新跟进状态或备注")
    p.add_argument("--id", required=True)
    p.add_argument("--status", choices=[
        "new", "reviewing", "contacted", "replied", "qualified", "won", "ignored"
    ], default=None)
    p.add_argument("--note", default=None)
    p.add_argument("--append-note", default=None)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_update)

    # export
    p = sub.add_parser("export", parents=[common], help="导出 CSV / JSON / XLSX")
    p.add_argument("--format", choices=["csv", "json", "xlsx"], default="csv")
    p.add_argument("--output", default=None)
    p.add_argument("--grade", default=None)
    p.add_argument("--status", default=None)
    p.add_argument("--verdict", default=None)
    p.add_argument("--kind", default=None)
    p.add_argument("--source", default=None)
    p.add_argument("--min-score", type=int, default=None)
    p.add_argument("--include-rejected", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_export)

    # report
    p = sub.add_parser("report", parents=[common], help="生成 Markdown / HTML 报告")
    p.add_argument("--format", choices=["both", "md", "html"], default="both")
    p.add_argument("--limit", type=int, default=20)
    p.add_argument("--grade", default=None)
    p.add_argument("--status", default=None)
    p.add_argument("--verdict", default=None)
    p.add_argument("--kind", default=None)
    p.add_argument("--source", default=None)
    p.add_argument("--min-score", type=int, default=None)
    p.add_argument("--include-rejected", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_report)

    # serve
    p = sub.add_parser("serve", parents=[common], help="启动本地可写看板")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--open", action="store_true", dest="open_browser")
    p.set_defaults(func=cmd_serve)

    # stats
    p = sub.add_parser("stats", parents=[common], help="查看线索库统计")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_stats)

    # mark-query
    p = sub.add_parser("mark-query", parents=[common], help="把查询标记为已完成（含 0 结果）")
    p.add_argument("--query-id", default=None)
    p.add_argument("--query", default=None)
    p.add_argument("--results", type=int, default=0)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_mark_query)

    # demo
    p = sub.add_parser("demo", parents=[common], help="生成离线合成演示数据与报告")
    p.add_argument("--force", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_demo)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args) or 0)
    except CliError as exc:
        print("错误：" + str(exc), file=sys.stderr)
        return 2
    except (ConfigError, PlannerError, ReportError, DemoError) as exc:
        print("错误：" + str(exc), file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\n已取消。", file=sys.stderr)
        return 130
    except BrokenPipeError:
        return 0
