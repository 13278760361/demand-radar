"""Template-based reply drafts.

The host agent is expected to review and personalise these drafts.  They are
never sent automatically.
"""
from __future__ import annotations

import re
from typing import Any

from .utils import collapse_ws, contains_term, source_label, truncate


def _first_sentence(text: str) -> str:
    s = collapse_ws(text or "")
    if not s:
        return ""
    # Split on sentence punctuation, but keep short text intact.
    parts = re.split(r"(?<=[。！？!?\.])\s+|\n+", s)
    return parts[0].strip() if parts else s


def _quote(lead: dict[str, Any], limit: int = 72) -> str:
    snippet = _first_sentence(str(lead.get("snippet") or ""))
    title = str(lead.get("title") or "").strip()
    text = snippet if len(snippet) >= 12 else title
    return truncate(text or title, limit)


def _matched_keyword(lead: dict[str, Any], config: dict[str, Any]) -> str:
    text = f"{lead.get('title', '')} {lead.get('snippet', '')}"
    for term in config.get("target", {}).get("keywords") or []:
        if contains_term(text, term):
            return str(term)
    keywords = config.get("target", {}).get("keywords") or []
    return str(keywords[0]) if keywords else "这个需求"


def _matched_industry(lead: dict[str, Any], config: dict[str, Any]) -> str:
    text = f"{lead.get('title', '')} {lead.get('snippet', '')}"
    for term in config.get("target", {}).get("industry_keywords") or []:
        if contains_term(text, term):
            return str(term)
    return ""


def _product_line(config: dict[str, Any]) -> str:
    product = config.get("product") or {}
    return str(product.get("value_proposition") or product.get("description") or product.get("name") or "").strip()


def _target_line(config: dict[str, Any], language: str = "zh") -> str:
    target = config.get("target") or {}
    pain = (target.get("pain_points") or [""])[0]
    customer = target.get("customer_profile") or ("target teams" if language == "en" else "目标客户")
    if not pain:
        return str(customer)
    if language == "en":
        return f"{customer}, especially the pain point “{pain}”"
    return f"{customer}，尤其是「{pain}」这个问题"


def _smart_truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    cut = text[: max(1, limit - 1)]
    # Prefer cutting at a sentence boundary or a natural comma.
    for marker in ("。", "！", "？", ". ", "! ", "? ", "；", "，", "; ", ", "):
        pos = cut.rfind(marker)
        if pos >= max(30, limit // 2):
            return cut[: pos + len(marker)].rstrip() + "…"
    return cut.rstrip() + "…"


def choose_language(lead: dict[str, Any], config: dict[str, Any]) -> str:
    configured = str((config.get("outreach") or {}).get("language") or "auto").lower()
    if configured in {"zh", "en"}:
        return configured
    lang = str(lead.get("language") or "").lower()
    if lang in {"zh", "en"}:
        return lang
    target_langs = config.get("target", {}).get("languages") or []
    return "zh" if "zh" in target_langs else "en"


def build_draft(lead: dict[str, Any], config: dict[str, Any]) -> tuple[str, str]:
    """Return (draft_text, language)."""
    language = choose_language(lead, config)
    product = config.get("product") or {}
    target = config.get("target") or {}
    outreach = config.get("outreach") or {}
    max_chars = int(outreach.get("max_chars") or 220)
    sender_name = str(outreach.get("sender_name") or "").strip()
    sender_role = str(outreach.get("sender_role") or "").strip()
    product_name = str(product.get("name") or "我们的产品").strip()
    product_line = _product_line(config)
    keyword = _matched_keyword(lead, config)
    quote = _quote(lead)
    source = source_label(str(lead.get("source") or ""))
    author = str(lead.get("author") or "").strip().lstrip("@")

    if lead.get("kind") == "company":
        industry = _matched_industry(lead, config) or str((target.get("industry_keywords") or ["所在行业"])[0])
        if language == "zh":
            sender = f"我是{sender_name}" + (f"，{sender_role}" if sender_role else "") + "。"
            text = (
                f"你好，{sender}了解到贵司在{industry}领域的业务。"
                f"我们做{product_name}，帮助{_target_line(config, 'zh')}。"
                f"{product_line}。"
                f"如果贵司正在关注{keyword}，我可以发一份简短介绍/案例，方便转给相关同事。"
            )
        else:
            sender = f" I'm {sender_name}" + (f", {sender_role}" if sender_role else "") + "." if sender_name else ""
            text = (
                f"Hi — I came across {lead.get('title') or 'your company'} while researching {industry} businesses."
                f"{sender} We work on {product_name} for {_target_line(config, 'en')}. {product_line}."
                f" If {keyword} is on your roadmap, I can send a short overview for the right person."
            )
    else:
        if language == "zh":
            sender = f"我是{sender_name}" + (f"，{sender_role}" if sender_role else "") + "。" if sender_name else ""
            greeting = f"你好{(' ' + author) if author else ''}，"
            text = (
                f"{greeting}看到你在{source}的内容：“{quote}”。"
                f"{sender}我们做{product_name}，主要帮客户解决「{(target.get('pain_points') or ['这个需求'])[0]}」这类问题。"
                f"{product_line}。"
                f"如果你还在找方案，我可以发一个针对{keyword}的简短对比或案例，不需要先留联系方式。"
            )
        else:
            sender = f" I'm {sender_name}" + (f", {sender_role}" if sender_role else "") + "." if sender_name else ""
            greeting = f"Hi{(' ' + author) if author else ''} —"
            text = (
                f"{greeting} I saw your post on {source}: “{quote}”. "
                f"We built {product_name} for teams dealing with “{(target.get('pain_points') or ['this problem'])[0]}.”"
                f"{sender} {product_line}. "
                f"If you're still comparing options, I can share a short {keyword} comparison or example — no call needed."
            )
    text = " ".join(text.split())
    text = _smart_truncate(text, max_chars)
    return text, language


def apply_draft(lead: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    text, language = build_draft(lead, config)
    lead["draft"] = text
    lead["draft_language"] = language
    return lead
