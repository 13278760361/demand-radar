"""Markdown/HTML reports and spreadsheet exports."""
from __future__ import annotations

import csv
import html
import json
import re
import zipfile
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape

from . import constants as C
from .leads import lead_contact_summary, lead_public_dict, lead_reply, sort_leads
from .utils import (
    display_date,
    now_iso,
    safe_json_for_html,
    source_label,
)


class ReportError(Exception):
    pass


def _md_link(title: str, url: str) -> str:
    safe_title = str(title or "未命名线索").replace("\n", " ").replace("]", "\\]")
    return f"[{safe_title}](<{url}>)" if url else safe_title


def _md_quote(text: str) -> str:
    lines = str(text or "").strip().splitlines() or [""]
    return "\n".join("> " + line if line else ">" for line in lines)


def _local_time_label(iso: str | None = None) -> str:
    from datetime import datetime, timedelta, timezone
    from .utils import parse_datetime

    dt = parse_datetime(iso) if iso else None
    if dt is None:
        dt = parse_datetime(now_iso())
    try:
        from zoneinfo import ZoneInfo

        dt = dt.astimezone(ZoneInfo("Asia/Shanghai"))
    except Exception:
        dt = dt.astimezone(timezone(timedelta(hours=8)))
    return dt.strftime("%Y-%m-%d %H:%M")


def render_markdown(
    leads: list[dict[str, Any]],
    config: dict[str, Any],
    stats: dict[str, Any],
    *,
    generated_at: str | None = None,
    limit: int = 20,
    include_rejected: bool = False,
) -> str:
    product = config.get("product") or {}
    target = config.get("target") or {}
    lines: list[str] = []
    lines.append(f"# 需求雷达 · 全网获客报告")
    lines.append("")
    lines.append(f"- 产品/服务：{product.get('name', '')}")
    lines.append(f"- 目标客户：{target.get('customer_profile', '')}")
    lines.append(f"- 目标地区：{'、'.join(target.get('regions') or []) or '未限定'}")
    lines.append(f"- 生成时间：{_local_time_label(generated_at)}（Asia/Shanghai）")
    lines.append("")
    lines.append("## 数据概览")
    lines.append("")
    grade = stats.get("by_grade") or {}
    lines.append(f"- 总线索：{stats.get('total', 0)}（A {grade.get('A', 0)} / B {grade.get('B', 0)} / C {grade.get('C', 0)}）")
    lines.append(f"- 已发现公开联系方式：{stats.get('with_contacts', 0)}")
    lines.append(f"- 近 7 天新增：{stats.get('new_in_7_days', 0)}")
    if stats.get("queries"):
        q = stats["queries"]
        lines.append(f"- 搜索查询：已完成 {q.get('done', 0)} / 计划 {q.get('planned', 0)}")
    lines.append("")

    visible = sort_leads([l for l in leads if include_rejected or (l.get("review") or {}).get("verdict") != "reject"])
    if not visible:
        lines.append("## 暂无线索")
        lines.append("")
        lines.append("先运行 `plan` 生成全渠道搜索词，用宿主联网搜索采集结果，再用 `import` 或 `add` 入库。")
        lines.append("")
        return "\n".join(lines)

    lines.append(f"## 优先跟进（按评分，前 {min(limit, len(visible))} 条）")
    lines.append("")
    for index, lead in enumerate(visible[: max(0, limit)], start=1):
        review = lead.get("review") or {}
        verdict = review.get("verdict", "unreviewed")
        lines.append(f"### {index}. [{lead.get('grade', 'C')} · {lead.get('score', 0)} 分] {lead.get('title', '')}")
        lines.append("")
        meta = [
            source_label(str(lead.get("source") or "")),
            display_date(lead.get("published_at")) or "日期未知",
        ]
        if lead.get("author"):
            meta.append("@" + str(lead["author"]))
        if lead.get("kind") == "company":
            meta.append("目标公司")
        lines.append("- " + " · ".join(meta))
        if lead.get("url"):
            lines.append(f"- 原帖/官网：<{lead['url']}>")
        if lead.get("snippet"):
            lines.append(f"- 摘要：{lead['snippet'][:500]}")
        reasons = lead.get("score_reasons") or []
        if reasons:
            lines.append("- 评分依据：" + "；".join(reasons))
        contacts = lead_contact_summary(lead)
        lines.append(f"- 公开联系方式：{contacts}")
        if verdict != "unreviewed":
            label = C.VERDICT_LABELS.get(verdict, verdict)
            urgency = C.URGENCY_LABELS.get(review.get("urgency", "unknown"), "未知")
            lines.append(f"- 语义复核：{label}（紧急度：{urgency}）" + (f" — {review.get('reason', '')}" if review.get("reason") else ""))
        reply = lead_reply(lead)
        if reply:
            lines.append("- 建议回复：")
            lines.append("")
            lines.append(_md_quote(reply))
            lines.append("")
        lines.append("")

    lines.append("---")
    lines.append("")
    lines.append("说明：评分是排序辅助，不代表商机确认；发送前请人工核对原帖、平台规则与对方隐私预期。")
    lines.append("")
    return "\n".join(lines)


def load_dashboard_template() -> str:
    path = Path(__file__).resolve().parent / "assets" / "dashboard.html"
    if not path.exists():
        raise ReportError(f"缺少看板模板：{path}")
    return path.read_text(encoding="utf-8")


def _static_e(value: Any) -> str:
    """Escape a value for HTML text or a quoted attribute."""
    return html.escape("" if value is None else str(value), quote=True)


def _static_date_label(value: Any) -> str:
    text = str(value or "").strip()
    if not text:
        return "日期未知"
    match = re.match(r"^(\d{4}-\d{2}-\d{2})", text)
    return match.group(1) if match else text[:16]


def _static_safe_url(value: Any) -> str:
    url = str(value or "").strip()
    return url if url.lower().startswith(("http://", "https://")) else "#"


def _static_contact_chips(lead: dict[str, Any]) -> str:
    contacts = lead.get("contacts") or {}
    chips: list[str] = []
    for key, label in (
        ("emails", "✉"), ("phones", "☎"), ("wechat", "微信"),
        ("telegram", "TG"), ("whatsapp", "WA"),
    ):
        chips.extend(
            f'<span class="contact-chip">{label} {_static_e(value)}</span>'
            for value in contacts.get(key) or []
        )
    return f'<div class="contact-row">{"".join(chips)}</div>' if chips else ""


def _static_lead_card(lead: dict[str, Any]) -> str:
    """Render a readable lead card without JavaScript.

    The interactive dashboard replaces this markup after JavaScript starts.
    Keeping a complete server-rendered copy in the initial document means the
    offline report remains useful in mail/file previews and readers that block
    inline scripts.
    """
    review = lead.get("review") or {}
    verdict = str(review.get("verdict") or "unreviewed")
    verdict = verdict if verdict in C.VERDICT_LABELS else "unreviewed"
    urgency = str(review.get("urgency") or "unknown")
    grade = lead.get("grade") if lead.get("grade") in {"A", "B", "C"} else "C"
    reply = str(lead.get("reply") or lead.get("draft") or "").strip()
    title = _static_e(lead.get("title") or "未命名线索")
    link = _static_safe_url(lead.get("url"))
    parts = [
        f'<article class="lead-card grade-{grade}{" rejected" if verdict == "reject" else ""}" data-id="{_static_e(lead.get("id"))}">',
        '<div class="card-top"><div class="badges">',
        f'<span class="score">{_static_e(lead.get("score", 0))}</span>',
        f'<span class="badge grade-{grade}">{grade} 级</span>',
        f'<span class="badge source">{_static_e(lead.get("source_label") or lead.get("source") or "未知来源")}</span>',
        f'<span class="badge kind">{_static_e(C.MODE_LABELS.get(str(lead.get("kind") or ""), lead.get("kind") or "需求信号"))}</span>',
        f'<span class="badge {verdict}">{_static_e(C.VERDICT_LABELS.get(verdict, verdict))}</span>',
        f'<span class="date-text">{_static_e(_static_date_label(lead.get("published_at")))}</span>',
        '</div>',
        f'<a href="{_static_e(link)}" target="_blank" rel="noopener noreferrer">打开原帖 ↗</a>',
        '</div>',
    ]
    if link == "#":
        parts.append(f'<h3 class="title">{title}</h3>')
    else:
        parts.append(
            f'<h3 class="title"><a href="{_static_e(link)}" target="_blank" '
            f'rel="noopener noreferrer">{title}</a></h3>'
        )
    if lead.get("snippet"):
        parts.append(f'<p class="snippet clip">{_static_e(lead.get("snippet"))}</p>')
    reasons = list(lead.get("score_reasons") or [])
    if reasons:
        parts.append(
            '<div class="reason-row">'
            + "".join(f'<span class="reason-chip">{_static_e(item)}</span>' for item in reasons)
            + "</div>"
        )
    detected = list(lead.get("matched_keywords") or [])
    if detected:
        parts.append(
            '<div class="reason-row">'
            + "".join(
                f'<span class="reason-chip">关键词：{_static_e(item)}</span>'
                for item in detected[:6]
            )
            + "</div>"
        )
    if verdict != "unreviewed":
        reason_text = (
            " — " + _static_e(review.get("reason")) if review.get("reason") else ""
        )
        parts.append(
            '<div class="review-text"><strong>语义复核：</strong>'
            f'{_static_e(C.VERDICT_LABELS.get(verdict, verdict))}（紧急度：'
            f'{_static_e(C.URGENCY_LABELS.get(urgency, "未知"))}）'
            f'{reason_text}</div>'
        )
    parts.append(_static_contact_chips(lead))
    if lead.get("notes"):
        parts.append(f'<div class="notes">{_static_e(lead.get("notes"))}</div>')
    if reply:
        source_note = "已人工/Agent 复核" if lead.get("reply") else "模板草稿，需个性化"
        parts.extend(
            [
                f'<details class="reply"><summary>建议回复 <span>{source_note}</span></summary>',
                f'<div class="reply-text">{_static_e(reply)}</div>',
                '</details>',
            ]
        )
    meta = f'<span>作者：@{_static_e(lead.get("author"))}</span>' if lead.get("author") else ""
    status = str(lead.get("status") or "new")
    status_label = C.STATUS_LABELS.get(status, status)
    parts.extend(
        [
            '<div class="card-foot">',
            f'<div class="meta">{meta}</div>',
            f'<div class="status-box">跟进状态：{_static_e(status_label)}</div>',
            '</div></article>',
        ]
    )
    return "\n".join(parts)


def _static_dashboard_html(leads: list[dict[str, Any]]) -> tuple[str, str]:
    """Return initial stats and lead cards that work before JavaScript runs."""
    by_grade = {"A": 0, "B": 0, "C": 0}
    unreviewed = 0
    contacts = 0
    for lead in leads:
        grade = lead.get("grade")
        if grade in by_grade:
            by_grade[grade] += 1
        if (lead.get("review") or {}).get("verdict", "unreviewed") == "unreviewed":
            unreviewed += 1
        contact_map = lead.get("contacts") or {}
        if any(contact_map.get(key) for key in ("emails", "phones", "wechat", "telegram", "whatsapp")):
            contacts += 1
    cards = [
        (len(leads), "全网线索"),
        (by_grade["A"], "A 级优先"),
        (unreviewed, "待语义复核"),
        (contacts, "有公开联系方式"),
    ]
    stats_html = "".join(
        f'<div class="stat"><div class="num">{number}</div><div class="lbl">{label}</div></div>'
        for number, label in cards
    )
    # Match the dashboard's default ordering: non-rejected first, then score.
    ordered = sorted(
        leads,
        key=lambda lead: (
            1 if (lead.get("review") or {}).get("verdict") == "reject" else 0,
            -int(lead.get("score", 0) or 0),
        ),
    )
    return stats_html, "\n".join(_static_lead_card(lead) for lead in ordered)


def render_dashboard(
    leads: list[dict[str, Any]],
    config: dict[str, Any],
    stats: dict[str, Any],
    *,
    generated_at: str | None = None,
    serve: bool = False,
) -> str:
    template = load_dashboard_template()
    product = config.get("product") or {}
    target = config.get("target") or {}
    public = [lead_public_dict(lead) for lead in leads]
    # The source filter only lists sources that actually have leads.  Expose
    # every enabled channel separately so a brand-new workspace (or a channel
    # the host search tool has not surfaced yet) is still visibly supported.
    from .planner import available_channels

    channel_ids: list[str] = []
    for mode in C.KINDS:
        for cid in available_channels(config, mode):
            if cid not in channel_ids:
                channel_ids.append(cid)
    channel_infos = [
        {
            "id": cid,
            "label": C.CHANNELS.get(cid, {}).get("label", cid),
            "short": C.CHANNELS.get(cid, {}).get("short", cid),
            "modes": list(C.CHANNELS.get(cid, {}).get("modes", [])),
        }
        for cid in channel_ids
    ]
    data = {
        "leads": public,
        "stats": stats,
        "config": {
            "product": {
                "name": product.get("name", ""),
                "description": product.get("description", ""),
                "value_proposition": product.get("value_proposition", ""),
            },
            "target": {
                "customer_profile": target.get("customer_profile", ""),
                "regions": target.get("regions", []),
                "languages": target.get("languages", []),
            },
            "channels": channel_infos,
        },
        "generated_at": generated_at or now_iso(),
    }
    static_stats, static_leads = _static_dashboard_html(public)
    replacements = {
        "__PRODUCT_NAME_HTML__": html.escape(str(product.get("name", "") or "未命名产品")),
        "__TARGET_PROFILE_HTML__": html.escape(str(target.get("customer_profile", "") or "未填写目标客户")),
        "__GENERATED_AT__": html.escape(_local_time_label(generated_at)),
        "__DR_DATA_JSON__": safe_json_for_html(data),
        "__SERVE_MODE__": "true" if serve else "false",
        "__STATIC_STATS_HTML__": static_stats,
        "__STATIC_LEADS_HTML__": static_leads,
    }
    out = template
    for key, value in replacements.items():
        out = out.replace(key, value)
    return out


def _contacts_text(contacts: dict[str, Any], key: str) -> str:
    vals = contacts.get(key) or []
    return "; ".join(str(v) for v in vals)


def _csv_safe(value: Any) -> str:
    s = "" if value is None else str(value)
    if s[:1] in {"=", "+", "-", "@"}:
        return "'" + s
    return s


CSV_COLUMNS = [
    ("id", "ID"),
    ("title", "标题/公司"),
    ("url", "链接"),
    ("kind", "类型"),
    ("source", "渠道ID"),
    ("source_label", "渠道"),
    ("author", "作者/联系人"),
    ("published_at", "发布时间"),
    ("score", "评分"),
    ("grade", "评级"),
    ("status", "状态ID"),
    ("status_label", "状态"),
    ("verdict", "复核结论ID"),
    ("verdict_label", "复核结论"),
    ("urgency", "紧急度"),
    ("review_reason", "复核理由"),
    ("reply", "建议回复"),
    ("draft", "模板草稿"),
    ("emails", "邮箱"),
    ("phones", "电话"),
    ("wechat", "微信"),
    ("telegram", "Telegram"),
    ("whatsapp", "WhatsApp"),
    ("matched_keywords", "匹配关键词"),
    ("matched_intent", "命中意向词"),
    ("score_reasons", "评分依据"),
    ("snippet", "摘要"),
    ("queries", "搜索词"),
    ("notes", "备注"),
    ("first_seen_at", "首次发现"),
    ("reviewed_at", "复核时间"),
]


def csv_row(lead: dict[str, Any]) -> dict[str, str]:
    public = lead_public_dict(lead)
    contacts = public.get("contacts") or {}
    review = public.get("review") or {}
    verdict = review.get("verdict", "unreviewed")
    row = {
        "id": public.get("id", ""),
        "title": public.get("title", ""),
        "url": public.get("url", ""),
        "kind": C.MODE_LABELS.get(public.get("kind", ""), public.get("kind", "")),
        "source": public.get("source", ""),
        "source_label": public.get("source_label", ""),
        "author": public.get("author", ""),
        "published_at": display_date(public.get("published_at")),
        "score": public.get("score", 0),
        "grade": public.get("grade", "C"),
        "status": public.get("status", "new"),
        "status_label": C.STATUS_LABELS.get(public.get("status", "new"), public.get("status", "")),
        "verdict": verdict,
        "verdict_label": C.VERDICT_LABELS.get(verdict, verdict),
        "urgency": C.URGENCY_LABELS.get(review.get("urgency", "unknown"), review.get("urgency", "")),
        "review_reason": review.get("reason", ""),
        "reply": public.get("reply", ""),
        "draft": public.get("draft", ""),
        "emails": _contacts_text(contacts, "emails"),
        "phones": _contacts_text(contacts, "phones"),
        "wechat": _contacts_text(contacts, "wechat"),
        "telegram": _contacts_text(contacts, "telegram"),
        "whatsapp": _contacts_text(contacts, "whatsapp"),
        "matched_keywords": "; ".join(public.get("matched_keywords") or []),
        "matched_intent": "; ".join(public.get("matched_intent") or []),
        "score_reasons": "; ".join(public.get("score_reasons") or []),
        "snippet": public.get("snippet", ""),
        "queries": " | ".join(public.get("queries") or []),
        "notes": public.get("notes", ""),
        "first_seen_at": display_date(public.get("first_seen_at")),
        "reviewed_at": display_date(review.get("reviewed_at")),
    }
    # Keep URLs intact; prefix formula-looking text in all other columns.
    return {key: (value if key == "url" else _csv_safe(value)) for key, value in row.items()}


def export_csv(leads: list[dict[str, Any]], path: Path) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=[label for _, label in CSV_COLUMNS], quoting=csv.QUOTE_MINIMAL)
        writer.writeheader()
        for lead in leads:
            row = csv_row(lead)
            writer.writerow({label: row.get(key, "") for key, label in CSV_COLUMNS})
    return len(leads)


def export_json(leads: list[dict[str, Any]], path: Path) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump([lead_public_dict(l) for l in leads], f, ensure_ascii=False, indent=2)
        f.write("\n")
    return len(leads)


_XLSX_ILLEGAL_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


def _xlsx_text(value: Any) -> str:
    text = "" if value is None else str(value)
    # Excel's cell limit and characters forbidden by XML 1.0.
    return _XLSX_ILLEGAL_XML.sub("", text)[:32767]


def _xlsx_col_letter(index: int) -> str:
    result = ""
    while index > 0:
        index, remainder = divmod(index - 1, 26)
        result = chr(65 + remainder) + result
    return result


def _xlsx_display_width(value: str) -> int:
    return sum(2 if ord(char) > 0x2E7F else 1 for char in value)


def export_xlsx(leads: list[dict[str, Any]], path: Path) -> int:
    """Write a real .xlsx workbook using only the Python standard library.

    The package promises zero third-party dependencies, so a missing optional
    openpyxl install must not break the XLSX export path.  Cells are stored as
    inline text (never formulas), which also neutralises CSV-style injection.
    """
    if len(leads) > 1_048_575:
        raise ReportError("XLSX 单表最多支持 1,048,575 条线索；请先筛选或拆分导出。")
    path.parent.mkdir(parents=True, exist_ok=True)
    headers = [label for _, label in CSV_COLUMNS]
    rows: list[list[str]] = [headers]
    for lead in leads:
        row = csv_row(lead)
        rows.append([_xlsx_text(row.get(key, "")) for key, _ in CSV_COLUMNS])

    column_count = len(headers)
    last_column = _xlsx_col_letter(column_count)
    last_row = len(rows)
    row_xml: list[str] = []
    for row_index, values in enumerate(rows, start=1):
        cells: list[str] = []
        style = 1 if row_index == 1 else 0
        for col_index, value in enumerate(values, start=1):
            ref = f"{_xlsx_col_letter(col_index)}{row_index}"
            text = _xlsx_text(value)
            cells.append(
                f'<c r="{ref}" s="{style}" t="inlineStr"><is><t xml:space="preserve">{xml_escape(text)}</t></is></c>'
            )
        row_xml.append(f'<row r="{row_index}">' + "".join(cells) + "</row>")

    widths: list[str] = []
    for col_index in range(1, column_count + 1):
        display = max(
            _xlsx_display_width(_xlsx_text(row[col_index - 1]))
            for row in rows[: min(len(rows), 200)]
        )
        width = min(48, max(10, display + 2))
        widths.append(
            f'<col min="{col_index}" max="{col_index}" width="{width}" customWidth="1"/>'
        )

    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f'<dimension ref="A1:{last_column}{last_row}"/>'
        '<sheetViews><sheetView tabSelected="1" workbookViewId="0">'
        '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
        f'<selection pane="bottomLeft" activeCell="A2" sqref="A2"/></sheetView></sheetViews>'
        '<sheetFormatPr defaultRowHeight="18"/>'
        "<cols>" + "".join(widths) + "</cols>"
        "<sheetData>" + "".join(row_xml) + "</sheetData>"
        f'<autoFilter ref="A1:{last_column}{last_row}"/>'
        "</worksheet>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        "</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>"
    )
    workbook = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<bookViews><workbookView xWindow="0" yWindow="0" windowWidth="24000" windowHeight="12000"/></bookViews>'
        '<sheets><sheet name="线索" sheetId="1" r:id="rId1"/></sheets>'
        "</workbook>"
    )
    workbook_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        "</Relationships>"
    )
    styles = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<fonts count="2">'
        '<font><sz val="11"/><name val="Microsoft YaHei"/><family val="2"/></font>'
        '<font><b/><color rgb="FFFFFFFF"/><sz val="11"/><name val="Microsoft YaHei"/><family val="2"/></font>'
        "</fonts>"
        '<fills count="3"><fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FF1F3A5F"/><bgColor indexed="64"/></patternFill></fill></fills>'
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="2">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>'
        '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1" applyAlignment="1"><alignment vertical="center" horizontal="center" wrapText="1"/></xf>'
        "</cellXfs>"
        '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
        '<dxfs count="0"/><tableStyles count="0" defaultTableStyle="TableStyleMedium2" defaultPivotStyle="PivotStyleLight16"/>'
        "</styleSheet>"
    )
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", root_rels)
        archive.writestr("xl/workbook.xml", workbook)
        archive.writestr("xl/_rels/workbook.xml.rels", workbook_rels)
        archive.writestr("xl/styles.xml", styles)
        archive.writestr("xl/worksheets/sheet1.xml", sheet_xml)
    return len(leads)


def export_leads(leads: list[dict[str, Any]], path: Path, fmt: str) -> int:
    fmt = (fmt or "").lower()
    if fmt == "csv":
        return export_csv(leads, path)
    if fmt == "json":
        return export_json(leads, path)
    if fmt in {"xlsx", "excel"}:
        return export_xlsx(leads, path)
    if fmt in {"md", "markdown"}:
        # The caller normally uses render_markdown; keep this convenience.
        from .config import demo_config

        raise ReportError("Markdown 报告请使用 report 命令生成。")
    raise ReportError("不支持的导出格式；可选 csv / json / xlsx。")
