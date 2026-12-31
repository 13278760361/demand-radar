"""Deterministic lead scoring.

The host agent (WorkBuddy / DeepSeek Harness) still makes the final semantic
judgement.  This module exists to make a large, noisy result set searchable:
high-intent phrases, product fit, recency, source quality and contactability.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from . import constants as C
from .utils import channel_trust, contains_term, days_since, now_iso, now_utc, source_label


def _contains_any(text: str, terms: list[str]) -> list[str]:
    hits: list[str] = []
    for term in terms:
        t = str(term or "").strip()
        if t and contains_term(text, t) and t not in hits:
            hits.append(t)
    return hits


def has_contact(lead: dict[str, Any]) -> bool:
    contacts = lead.get("contacts") or {}
    if not isinstance(contacts, dict):
        return False
    return any(bool(contacts.get(key)) for key in ("emails", "phones", "wechat", "telegram", "whatsapp"))


def _max_source_trust(lead: dict[str, Any]) -> int:
    sources = [lead.get("source", "")] + list(lead.get("sources") or [])
    trust = 0
    for source in sources:
        if source:
            trust = max(trust, channel_trust(str(source)))
    return trust or channel_trust(str(lead.get("source") or ""))


def _recency_points(lead: dict[str, Any], now: datetime, table: list[tuple[float, int]], unknown: int) -> tuple[int, str]:
    days = days_since(lead.get("published_at"), now=now)
    if days is None:
        return unknown, "发布时间未知"
    for max_days, points in table:
        if days <= max_days:
            if days < 1:
                return points, "24 小时内发布"
            return points, f"约 {int(days)} 天前发布"
    return 0, "发布时间较久"


def score_demand(lead: dict[str, Any], config: dict[str, Any], now: datetime) -> dict[str, Any]:
    scoring = config.get("scoring") or {}
    weights = (scoring.get("demand_weights") or C.DEFAULT_SCORING["demand_weights"])
    target = config.get("target") or {}
    text = f"{lead.get('title', '')} {lead.get('snippet', '')}".lower()
    reasons: list[str] = []

    strong_terms = C.DEMAND_INTENT_TERMS["zh"] + C.DEMAND_INTENT_TERMS["en"]
    weak_terms = C.WEAK_INTENT_TERMS["zh"] + C.WEAK_INTENT_TERMS["en"]
    strong_hits = _contains_any(text, strong_terms)
    weak_hits = [h for h in _contains_any(text, weak_terms) if not any(h in s or s in h for s in strong_hits)]

    # A single strong phrase is meaningful; several reinforce one another.
    intent_points = 0
    if strong_hits:
        intent_points += 20 + min(20, (len(strong_hits) - 1) * 10)
        reasons.append("命中高意向表达：" + "、".join(strong_hits[:5]))
    if weak_hits:
        intent_points += 3 + min(6, (len(weak_hits) - 1) * 2)
        reasons.append("命中相关表达：" + "、".join(weak_hits[:5]))
    intent_points = min(int(weights.get("intent", 40)), intent_points)

    keywords = list(target.get("keywords") or [])
    pains = list(target.get("pain_points") or [])
    keyword_hits = _contains_any(text, keywords)
    pain_hits = _contains_any(text, pains)
    fit_points = min(int(weights.get("keyword_fit", 25)), 12 * len(keyword_hits) + 6 * len(pain_hits))
    if keyword_hits:
        reasons.append("匹配产品关键词：" + "、".join(keyword_hits[:5]))
    if pain_hits:
        reasons.append("命中客户痛点：" + "、".join(pain_hits[:4]))

    recency_points, reason = _recency_points(
        lead,
        now,
        [(7, int(weights.get("recency", 15))), (30, int(int(weights.get("recency", 15)) * 0.8)),
         (90, int(int(weights.get("recency", 15)) * 0.5)), (180, int(int(weights.get("recency", 15)) * 0.2))],
        unknown=max(1, int(int(weights.get("recency", 15)) * 0.25)),
    )
    if reason:
        reasons.append(reason)

    source_points = min(int(weights.get("source_trust", 10)), _max_source_trust(lead))
    reasons.append(f"来源可信度：{source_label(str(lead.get('source') or ''))}")

    contact_points = int(weights.get("contact", 5)) if has_contact(lead) else 0
    if contact_points:
        reasons.append("已发现公开联系方式")

    excluded_hits = _contains_any(text, list(target.get("exclude_keywords") or []))
    penalty = min(30, 15 * len(excluded_hits)) if excluded_hits else 0
    if excluded_hits:
        reasons.append("命中排除词：" + "、".join(excluded_hits[:4]))

    score = (
        int(weights.get("base", 5))
        + intent_points
        + fit_points
        + recency_points
        + source_points
        + contact_points
        - penalty
    )
    if excluded_hits:
        # An exclusion keyword is a hard demotion.  Keep such leads out of the
        # actionable A/B tiers so they only surface in a deliberate full view.
        score = min(score, max(0, int(scoring.get("grade_b", 45)) - 1))
    score = max(0, min(100, int(round(score))))

    return {
        "score": score,
        "matched_keywords": keyword_hits + pain_hits,
        "matched_intent": strong_hits,
        "score_reasons": reasons,
        "score_updated_at": now_iso(),
        "signals": {
            "intent_points": intent_points,
            "fit_points": fit_points,
            "recency_points": recency_points,
            "source_points": source_points,
            "contact_points": contact_points,
            "penalty": penalty,
            "excluded": bool(excluded_hits),
        },
    }


def score_company(lead: dict[str, Any], config: dict[str, Any], now: datetime) -> dict[str, Any]:
    scoring = config.get("scoring") or {}
    weights = (scoring.get("company_weights") or C.DEFAULT_SCORING["company_weights"])
    target = config.get("target") or {}
    text = f"{lead.get('title', '')} {lead.get('snippet', '')}".lower()
    reasons: list[str] = []

    industry_terms = list(target.get("industry_keywords") or [])
    generic_terms = list(target.get("keywords") or [])
    industry_hits = _contains_any(text, industry_terms)
    keyword_hits = _contains_any(text, generic_terms)
    if industry_terms:
        fit_points = min(int(weights.get("fit", 30)), 15 * len(industry_hits))
        if industry_hits:
            reasons.append("匹配目标行业：" + "、".join(industry_hits[:5]))
    else:
        fit_points = min(int(weights.get("fit", 30)), 8 * len(keyword_hits))
        if keyword_hits:
            reasons.append("匹配产品关键词：" + "、".join(keyword_hits[:5]))

    regions = list(target.get("regions") or [])
    region_hits = [
        r for r in regions
        if str(r).lower() in text or str(r).lower().removesuffix("省").removesuffix("市") in text
    ]
    region_points = int(weights.get("region", 10)) if region_hits else 0
    if region_hits:
        reasons.append("匹配目标地区：" + "、".join(region_hits[:3]))

    growth_terms = C.GROWTH_SIGNAL_TERMS["zh"] + C.GROWTH_SIGNAL_TERMS["en"]
    growth_hits = _contains_any(text, growth_terms)
    growth_points = min(int(weights.get("growth_signal", 15)), (8 + max(0, len(growth_hits) - 1) * 4) if growth_hits else 0)
    if growth_hits:
        reasons.append("命中扩张/采购信号：" + "、".join(growth_hits[:5]))

    recency_points, reason = _recency_points(
        lead,
        now,
        [
            (7, int(weights.get("recency", 10))),
            (30, int(int(weights.get("recency", 10)) * 0.8)),
            (90, int(int(weights.get("recency", 10)) * 0.5)),
            (180, int(int(weights.get("recency", 10)) * 0.2)),
        ],
        unknown=max(1, int(int(weights.get("recency", 10)) * 0.3)),
    )
    if reason:
        reasons.append(reason)

    source_points = min(int(weights.get("source_trust", 10)), _max_source_trust(lead))
    reasons.append(f"来源可信度：{source_label(str(lead.get('source') or ''))}")

    contact_points = int(weights.get("contact", 5)) if has_contact(lead) else 0
    if contact_points:
        reasons.append("已发现公开联系方式")

    excluded_hits = _contains_any(text, list(target.get("exclude_keywords") or []))
    penalty = min(30, 15 * len(excluded_hits)) if excluded_hits else 0
    if excluded_hits:
        reasons.append("命中排除词：" + "、".join(excluded_hits[:4]))

    score = (
        int(weights.get("base", 20))
        + fit_points
        + region_points
        + growth_points
        + recency_points
        + source_points
        + contact_points
        - penalty
    )
    if excluded_hits:
        score = min(score, max(0, int(scoring.get("grade_b", 45)) - 1))
    score = max(0, min(100, int(round(score))))

    return {
        "score": score,
        "matched_keywords": industry_hits + keyword_hits + growth_hits,
        "matched_intent": growth_hits,
        "score_reasons": reasons,
        "score_updated_at": now_iso(),
        "signals": {
            "fit_points": fit_points,
            "region_points": region_points,
            "growth_points": growth_points,
            "recency_points": recency_points,
            "source_points": source_points,
            "contact_points": contact_points,
            "penalty": penalty,
            "excluded": bool(excluded_hits),
        },
    }


def grade_for_score(score: int, config: dict[str, Any]) -> str:
    scoring = config.get("scoring") or {}
    grade_a = int(scoring.get("grade_a", 70))
    grade_b = int(scoring.get("grade_b", 45))
    if score >= grade_a:
        return "A"
    if score >= grade_b:
        return "B"
    return "C"


def score_lead(lead: dict[str, Any], config: dict[str, Any], now: datetime | None = None) -> dict[str, Any]:
    now = now or now_utc()
    result = score_company(lead, config, now) if lead.get("kind") == "company" else score_demand(lead, config, now)
    result["grade"] = grade_for_score(int(result["score"]), config)
    lead.update(result)
    return lead


def score_all(leads: list[dict[str, Any]], config: dict[str, Any], now: datetime | None = None) -> None:
    for lead in leads:
        score_lead(lead, config, now=now)
