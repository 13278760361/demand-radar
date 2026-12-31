"""All-web query planning and query-history bookkeeping."""
from __future__ import annotations

import re
from collections import Counter
from typing import Any, Iterable

from . import constants as C
from .utils import (
    canonical_source,
    detect_language,
    has_cjk,
    now_iso,
    query_id,
    split_list,
)


class PlannerError(Exception):
    pass


def channel_site_clause(channel_id: str) -> str:
    meta = C.CHANNELS.get(channel_id) or {}
    terms = meta.get("site_terms") or []
    if not terms:
        return ""
    if len(terms) == 1:
        return f"site:{terms[0]}"
    return "(" + " OR ".join(f"site:{t}" for t in terms) + ")"


def _target_languages(config: dict[str, Any]) -> list[str]:
    langs = [lang for lang in (config.get("target", {}).get("languages") or []) if lang in {"zh", "en"}]
    return langs or ["zh", "en"]


def available_channels(config: dict[str, Any], mode: str) -> list[str]:
    """Return channel ids enabled by the profile for the given mode."""
    langs = set(_target_languages(config))
    configured = config.get("channels") or []
    result: list[str] = []
    for cid, meta in C.CHANNELS.items():
        if configured and cid not in configured:
            continue
        if mode not in meta.get("modes", []):
            continue
        if not (set(meta.get("languages", [])) & langs):
            continue
        result.append(cid)
    # Preserve the curated order.
    return result


def _terms_for_angle(config: dict[str, Any], angle: dict[str, Any], mode: str) -> list[str]:
    target = config.get("target") or {}
    if mode == "company":
        terms = list(target.get("industry_keywords") or [])
        if not terms:
            terms = list(target.get("keywords") or [])
    else:
        key = angle.get("term") or "keywords"
        terms = list(target.get(key) or [])
    return [t for t in terms if str(t).strip()][:6]


def _term_allowed(term: str, language: str) -> bool:
    # English queries that contain Chinese characters are usually accidental.
    # Chinese queries may legitimately contain English product names.
    return not (language == "en" and has_cjk(term))


def _apply_site(query: str, channel_id: str) -> str:
    clause = channel_site_clause(channel_id)
    if clause:
        return f"{query} {clause}"
    return query


def _region_values(config: dict[str, Any]) -> list[str]:
    regions = split_list(config.get("target", {}).get("regions") or [])
    return regions[:2]


def _format_query(template: str, term: str, region: str) -> str:
    return " ".join(template.format(term=term, region=region).split())


def _angles_for_mode(mode: str) -> list[dict[str, Any]]:
    return C.COMPANY_ANGLES if mode == "company" else C.DEMAND_ANGLES


def _add_candidate(
    candidates: dict[str, dict[str, Any]],
    *,
    query: str,
    mode: str,
    angle: dict[str, Any],
    channel_id: str,
    language: str,
    score: float,
    term: str = "",
    region: str = "",
) -> None:
    query = " ".join(query.split()).strip()
    if not query:
        return
    qid = query_id(query)
    candidate = {
        "id": qid,
        "query": query,
        "mode": mode,
        "angle": angle.get("id", "custom"),
        "angle_label": angle.get("label", "自定义"),
        "channel": channel_id,
        "channel_label": C.CHANNELS.get(channel_id, {}).get("label", channel_id),
        "language": language,
        "score": round(float(score), 2),
        "term": term,
        "region": region,
    }
    existing = candidates.get(qid)
    if existing is None or candidate["score"] > existing["score"]:
        candidates[qid] = candidate


def generate_candidates(
    config: dict[str, Any],
    mode: str,
    *,
    channels: Iterable[str] | None = None,
    angles: Iterable[str] | None = None,
) -> list[dict[str, Any]]:
    if mode not in C.KINDS:
        raise PlannerError(f"未知 mode: {mode}")
    channels_allowed = set(available_channels(config, mode))
    if channels:
        channels_allowed &= set(channels)
    if not channels_allowed:
        raise PlannerError("当前配置没有可用于该模式的渠道，请检查 channels / languages。")

    angles_all = _angles_for_mode(mode)
    if angles:
        angles_all = [a for a in angles_all if a["id"] in set(angles)]
    if not angles_all:
        raise PlannerError("没有匹配的查询角度，请检查 --angles。")

    langs = _target_languages(config)
    regions = _region_values(config)
    primary_region = regions[0] if regions else ""
    candidates: dict[str, dict[str, Any]] = {}

    for cid in channels_allowed:
        meta = C.CHANNELS[cid]
        for angle in angles_all:
            terms = [t for t in _terms_for_angle(config, angle, mode)]
            if not terms:
                continue
            for language in langs:
                if language not in meta.get("languages", []):
                    continue
                templates = (angle.get("templates") or {}).get(language) or []
                for template in templates:
                    uses_region = "{region}" in template
                    if uses_region and not primary_region:
                        continue
                    region_values = regions if uses_region else [""]
                    for term in terms:
                        if not _term_allowed(term, language):
                            continue
                        for region in region_values:
                            q = _format_query(template, term, region)
                            q = _apply_site(q, cid)
                            score = 100.0 * float(angle.get("weight", 0.8)) * float(meta.get("weight", 0.8))
                            _add_candidate(
                                candidates,
                                query=q,
                                mode=mode,
                                angle=angle,
                                channel_id=cid,
                                language=language,
                                score=score,
                                term=term,
                                region=region,
                            )

    # Custom queries are full queries supplied by the user.  They are not
    # decorated with site: filters and are always high priority.
    custom_angle = {"id": "custom", "label": "自定义查询"}
    for item in config.get("custom_queries") or []:
        if not isinstance(item, dict):
            continue
        if item.get("mode", "demand") != mode:
            continue
        query = str(item.get("query") or "").strip()
        if not query:
            continue
        _add_candidate(
            candidates,
            query=query,
            mode=mode,
            angle=custom_angle,
            channel_id="web",
            language=detect_language(query) if detect_language(query) in {"zh", "en"} else "zh",
            score=100.0,
        )

    if not candidates:
        raise PlannerError("没有生成任何查询；请检查关键词、地区、渠道和语言配置。")
    return list(candidates.values())


def select_diverse(candidates: list[dict[str, Any]], limit: int) -> list[dict[str, Any]]:
    """Pick a broad mix of angles and channels rather than one dominant query."""
    if limit <= 0:
        return []
    remaining = list(candidates)
    selected: list[dict[str, Any]] = []
    angle_counts: Counter[str] = Counter()
    channel_counts: Counter[str] = Counter()
    while remaining and len(selected) < limit:
        best_index = 0
        best_effective = -1.0
        for idx, candidate in enumerate(remaining):
            effective = float(candidate.get("score", 0.0))
            effective *= 0.90 ** angle_counts[candidate.get("angle", "")]
            effective *= 0.92 ** channel_counts[candidate.get("channel", "")]
            if effective > best_effective:
                best_effective = effective
                best_index = idx
        chosen = remaining.pop(best_index)
        selected.append(chosen)
        angle_counts[chosen.get("angle", "")] += 1
        channel_counts[chosen.get("channel", "")] += 1
    selected.sort(key=lambda q: (-float(q.get("score", 0.0)), q.get("query", "")))
    return selected


def build_plan(
    config: dict[str, Any],
    mode: str,
    *,
    limit: int | None = None,
    channels: Iterable[str] | None = None,
    angles: Iterable[str] | None = None,
    exclude_done: bool = False,
    history: dict[str, Any] | None = None,
) -> dict[str, Any]:
    plan_cfg = config.get("query_plan") or {}
    max_limit = max(1, int(plan_cfg.get("max_limit", 200) or 200))
    default_limit = max(1, min(max_limit, int(plan_cfg.get("default_limit", 24) or 24)))
    limit = max(1, min(max_limit, int(limit if limit is not None else default_limit)))

    candidates = generate_candidates(config, mode, channels=channels, angles=angles)
    excluded_ids: set[str] = set()
    if exclude_done and history:
        for qid, entry in (history.get("queries") or {}).items():
            if entry.get("last_run_at") or entry.get("results"):
                excluded_ids.add(qid)
    usable = [c for c in candidates if c["id"] not in excluded_ids]
    selected = select_diverse(usable, limit)

    return {
        "mode": mode,
        "limit": limit,
        "candidate_count": len(candidates),
        "excluded_done": len(candidates) - len(usable),
        "selected_count": len(selected),
        "queries": selected,
        "generated_at": now_iso(),
        "tip": (
            "把每条 query 交给宿主联网搜索工具；只导入真正表达需求/匹配目标的结果，"
            "并用 query_id 入库，脚本会自动记录查询历史。"
        ),
    }


def register_plan(history: dict[str, Any], plan: dict[str, Any]) -> None:
    queries = history.setdefault("queries", {})
    now = plan.get("generated_at") or now_iso()
    for item in plan.get("queries") or []:
        qid = item["id"]
        entry = queries.setdefault(qid, {})
        entry.update(
            {
                "query": item.get("query", ""),
                "mode": item.get("mode", "demand"),
                "angle": item.get("angle", ""),
                "channel": item.get("channel", ""),
                "language": item.get("language", ""),
                "last_planned_at": now,
            }
        )
        entry["plan_count"] = int(entry.get("plan_count", 0)) + 1
        entry.setdefault("first_planned_at", now)
        entry.setdefault("last_run_at", "")
        entry.setdefault("results", 0)


def mark_query_done(
    history: dict[str, Any],
    *,
    qid: str | None = None,
    query: str | None = None,
    results: int = 0,
    now: str | None = None,
) -> dict[str, Any]:
    """Mark a query as searched.  Returns the history entry."""
    queries = history.setdefault("queries", {})
    qid = qid or (query_id(query) if query else "")
    if not qid:
        raise PlannerError("需要 query_id 或 query。")
    entry = queries.setdefault(qid, {})
    if query and not entry.get("query"):
        entry["query"] = " ".join(query.split())
    if query:
        entry.setdefault("query", " ".join(query.split()))
    entry["last_run_at"] = now or now_iso()
    entry["results"] = max(int(entry.get("results", 0) or 0), int(results or 0))
    entry.setdefault("mode", "")
    entry.setdefault("angle", "")
    entry.setdefault("channel", "")
    entry.setdefault("language", "")
    return entry


def find_query_id(history: dict[str, Any], query: str | None) -> str | None:
    if not query:
        return None
    target = " ".join(query.lower().split())
    for qid, entry in (history.get("queries") or {}).items():
        if " ".join(str(entry.get("query", "")).lower().split()) == target:
            return qid
    return None


def mark_done_for_record(
    history: dict[str, Any],
    record: dict[str, Any],
    *,
    now: str | None = None,
) -> None:
    qid = record.get("query_id") or None
    query = record.get("query") or record.get("query_text") or None
    if not qid and query:
        qid = find_query_id(history, str(query)) or query_id(str(query))
    if not qid:
        return
    if not (history.get("queries") or {}).get(qid) and query:
        history.setdefault("queries", {})[qid] = {"query": " ".join(str(query).split())}
    mark_query_done(history, qid=qid, query=str(query) if query else None, results=1, now=now)


def history_stats(history: dict[str, Any]) -> dict[str, Any]:
    queries = history.get("queries") or {}
    done = sum(1 for q in queries.values() if q.get("last_run_at"))
    return {"planned": len(queries), "done": done, "pending": len(queries) - done}


def validate_mode(mode: str) -> str:
    mode = str(mode or "demand").lower()
    if mode not in C.KINDS:
        raise PlannerError("mode 只能是 demand 或 company。")
    return mode


def normalize_channel_list(values: Iterable[str] | None) -> list[str]:
    if not values:
        return []
    result: list[str] = []
    for value in values:
        cid = canonical_source(value)
        if cid and cid not in result:
            result.append(cid)
    return result


def mentions_region(text: str, region: str) -> bool:
    if not region:
        return False
    t = (text or "").lower()
    r = region.lower()
    if r in t:
        return True
    # Common short forms for Chinese regions, e.g. "广东省深圳市" and "深圳".
    for suffix in ("特别行政区", "自治区", "省", "市", "县", "区"):
        if r.endswith(suffix) and len(r) > len(suffix) + 1:
            short = r[: -len(suffix)]
            if short and short in t:
                return True
    return False
