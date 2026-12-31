"""Lead normalization, contact extraction, dedupe and merging."""
from __future__ import annotations

import html
import re
from datetime import datetime
from typing import Any

from . import constants as C
from .scoring import has_contact, score_lead
from .utils import (
    canonical_source,
    channel_trust,
    clean_field,
    clean_multiline,
    days_since,
    detect_language,
    is_http_url,
    lead_id,
    normalize_url,
    now_iso,
    now_utc,
    parse_datetime,
    query_id,
    source_label,
    split_list,
    to_iso,
    unique_preserve,
)

CONTACT_KEYS = ("emails", "phones", "wechat", "telegram", "whatsapp")
SOCIAL_KEYS = ("wechat", "telegram", "whatsapp")

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_PHONE_CN_MOBILE_RE = re.compile(r"(?<!\d)(?:\+?86[\-\s]?)?(1[3-9]\d{9})(?!\d)")
_PHONE_CN_LANDLINE_RE = re.compile(r"(?<!\d)(0\d{2,3}[\-\s]?\d{7,8})(?!\d)")
_PHONE_INTL_RE = re.compile(r"(?<![\w+])(\+\d{1,3}[\d\s().\-]{6,17}\d)(?!\d)")
_WECHAT_RE = re.compile(
    r"(?:微信号?|wechat\s*id|wechat|weixin|vx|v信|威信)\s*[:：]?\s*([A-Za-z][A-Za-z0-9_\-]{5,19})",
    re.I,
)
_WXID_RE = re.compile(r"(wxid_[A-Za-z0-9_\-]{5,30})", re.I)
_TELEGRAM_RE = re.compile(r"(?:https?://)?t\.me/([A-Za-z0-9_]{5,32})", re.I)
_TELEGRAM2_RE = re.compile(r"(?:telegram|tg)\s*[:：@]\s*@?([A-Za-z0-9_]{5,32})", re.I)
_WHATSAPP_RE = re.compile(r"wa\.me/(\d{8,15})", re.I)
_WHATSAPP2_RE = re.compile(r"(?:whatsapp|whats\s*app)\s*[:：]?\s*(\+?[\d\s().\-]{8,20}\d)", re.I)

_EMAIL_PLACEHOLDERS = {
    "example.com", "example.org", "example.net", "domain.com", "email.com",
    "yourdomain.com", "yourcompany.com", "test.com", "localhost", "sentry.io",
}
_BAD_EMAIL_WORDS = ("yourname", "your.name", "your_email", "name@", "you@", "user@", "email@")
_IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp", ".ico")


def empty_contacts() -> dict[str, list[str]]:
    return {key: [] for key in CONTACT_KEYS}


def _clean_email(value: str) -> str:
    return value.strip().strip(".,;:()[]{}<>\"'").lower()


def _clean_phone(value: str) -> str:
    raw = str(value).strip()
    plus = raw.startswith("+")
    digits = re.sub(r"\D", "", raw)
    if not digits:
        return ""
    had_0086 = digits.startswith("0086")
    if digits.startswith("0086"):
        digits = digits[4:]
        plus = True
    # Store mainland mobile numbers in one canonical form whether the source
    # wrote 13800138000, 86 138 0013 8000 or +86 138 0013 8000.
    if re.fullmatch(r"1[3-9]\d{9}", digits):
        return "+86" + digits
    if re.fullmatch(r"861[3-9]\d{9}", digits):
        return "+" + digits
    if plus:
        if had_0086 and not digits.startswith("86"):
            return "+86" + digits
        return "+" + digits
    return digits


def _dedupe_contacts(contacts: dict[str, list[str]]) -> dict[str, list[str]]:
    out = empty_contacts()
    for key in CONTACT_KEYS:
        vals = contacts.get(key) or []
        if isinstance(vals, str):
            vals = split_list(vals)
        cleaned: list[str] = []
        for value in vals:
            s = str(value).strip()
            if key == "emails":
                s = _clean_email(s)
            elif key in {"phones", "whatsapp"}:
                s = _clean_phone(s)
            elif key in {"wechat", "telegram"}:
                s = s.lstrip("@").strip()
            if not s:
                continue
            if key == "emails" and not _EMAIL_RE.fullmatch(s):
                continue
            if s not in cleaned:
                cleaned.append(s)
        out[key] = cleaned[:20]
    return out


def extract_contacts(text: str, config: dict[str, Any] | None = None) -> dict[str, list[str]]:
    """Extract publicly visible business contact details from text.

    This is deliberately conservative: it looks for explicit email addresses,
    phone numbers and labelled social handles.  It does not guess, enrich from
    private databases or bypass login/paywalls.
    """
    config = config or {}
    privacy = config.get("privacy") or C.DEFAULT_PRIVACY
    if not privacy.get("extract_contacts", True):
        return empty_contacts()
    raw = str(text or "")
    contacts = empty_contacts()
    if not raw:
        return contacts

    for match in _EMAIL_RE.findall(raw):
        email = _clean_email(match)
        domain = email.rsplit("@", 1)[-1] if "@" in email else ""
        local = email.split("@", 1)[0]
        if domain in _EMAIL_PLACEHOLDERS or domain.endswith(_IMAGE_SUFFIXES):
            continue
        if any(word in email for word in _BAD_EMAIL_WORDS):
            continue
        if email not in contacts["emails"]:
            contacts["emails"].append(email)

    if privacy.get("allow_phone", True):
        for match in _PHONE_CN_MOBILE_RE.findall(raw):
            phone = _clean_phone(match)
            if phone and phone not in contacts["phones"]:
                contacts["phones"].append(phone)
        for match in _PHONE_CN_LANDLINE_RE.findall(raw):
            phone = _clean_phone(match)
            if phone and phone not in contacts["phones"]:
                contacts["phones"].append(phone)
        for match in _PHONE_INTL_RE.findall(raw):
            digits = re.sub(r"\D", "", match)
            if 8 <= len(digits) <= 15:
                phone = _clean_phone(match)
                if phone and phone not in contacts["phones"]:
                    contacts["phones"].append(phone)

    if privacy.get("allow_social", False):
        for match in _WECHAT_RE.findall(raw):
            if match and match not in contacts["wechat"]:
                contacts["wechat"].append(match)
        for match in _WXID_RE.findall(raw):
            if match and match not in contacts["wechat"]:
                contacts["wechat"].append(match)
        for match in _TELEGRAM_RE.findall(raw):
            if match and match not in contacts["telegram"]:
                contacts["telegram"].append(match)
        for match in _TELEGRAM2_RE.findall(raw):
            if match and match not in contacts["telegram"]:
                contacts["telegram"].append(match)
        for match in _WHATSAPP_RE.findall(raw):
            phone = _clean_phone(match)
            if phone and phone not in contacts["whatsapp"]:
                contacts["whatsapp"].append(phone)
        for match in _WHATSAPP2_RE.findall(raw):
            phone = _clean_phone(match)
            if phone and phone not in contacts["whatsapp"]:
                contacts["whatsapp"].append(phone)

    return _dedupe_contacts(contacts)


def merge_contacts(*contact_sets: dict[str, Any] | None) -> dict[str, list[str]]:
    merged = empty_contacts()
    for contacts in contact_sets:
        if not contacts:
            continue
        if not isinstance(contacts, dict):
            continue
        normalized = _dedupe_contacts(contacts)
        for key in CONTACT_KEYS:
            for value in normalized[key]:
                if value not in merged[key]:
                    merged[key].append(value)
    return merged


def _explicit_contacts(record: dict[str, Any]) -> dict[str, list[str]]:
    contacts = empty_contacts()
    nested = record.get("contacts")
    if isinstance(nested, dict):
        for key in CONTACT_KEYS:
            vals = nested.get(key)
            if isinstance(vals, str):
                vals = split_list(vals)
            if isinstance(vals, (list, tuple)):
                contacts[key].extend(str(v) for v in vals if v)
    elif isinstance(nested, list):
        # A list of "name: value" / plain values is treated as emails if it
        # looks like one; otherwise keep it out of the structured fields.
        for item in nested:
            s = str(item or "").strip()
            if _EMAIL_RE.fullmatch(s):
                contacts["emails"].append(s)
            elif s.lower().startswith("wechat:"):
                contacts["wechat"].append(s.split(":", 1)[1].strip())
    for key, singular in (
        ("emails", "email"),
        ("phones", "phone"),
        ("wechat", "wechat"),
        ("telegram", "telegram"),
        ("whatsapp", "whatsapp"),
    ):
        raw = record.get(key, record.get(singular))
        if raw is None:
            continue
        vals = split_list(raw) if isinstance(raw, str) else raw if isinstance(raw, (list, tuple)) else [raw]
        contacts[key].extend(str(v) for v in vals if v)
    return _dedupe_contacts(contacts)


def _first(record: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        value = record.get(key)
        if value is not None and str(value).strip() != "":
            return value
    return ""


def _normalize_kind(value: Any) -> str:
    s = str(value or "").strip().lower()
    if s in {"company", "公司", "企业", "目标公司", "account", "b2b"}:
        return "company"
    return "demand"


def _normalize_status(value: Any) -> str:
    s = str(value or "").strip().lower()
    return s if s in C.STATUSES else "new"


def _normalize_published_at(value: Any, now: datetime) -> str:
    if not value:
        return ""
    dt = parse_datetime(value, now=now)
    if dt:
        return to_iso(dt)
    return clean_field(value, 60)


def _newer_date(old: str, new: str, now: datetime) -> str:
    if not old:
        return new
    if not new:
        return old
    old_dt = parse_datetime(old, now=now)
    new_dt = parse_datetime(new, now=now)
    if old_dt and new_dt:
        return new if new_dt > old_dt else old
    return old


def normalize_record(
    record: dict[str, Any],
    config: dict[str, Any],
    now: datetime | None = None,
) -> dict[str, Any]:
    """Convert a loosely-shaped search result into a stable lead record."""
    if not isinstance(record, dict):
        raise ValueError("每条线索必须是 JSON 对象。")
    now = now or now_utc()

    title = clean_field(_first(record, "title", "name", "company", "company_name", "标题", "公司"), 300)
    url_raw = str(_first(record, "url", "link", "website", "homepage", "链接", "官网")).strip()
    url = normalize_url(url_raw)
    if not title:
        raise ValueError("缺少 title（线索标题/公司名）。")
    if not url_raw:
        raise ValueError("缺少 url（原始链接/官网）。")
    if not is_http_url(url):
        raise ValueError("url 必须是有效的 http/https 链接。")

    snippet = clean_field(_first(record, "snippet", "description", "summary", "content", "摘要", "描述"), 4000)
    author = clean_field(_first(record, "author", "user", "byline", "username", "作者"), 120)
    author_url = normalize_url(_first(record, "author_url", "user_url", "作者链接"))
    if not is_http_url(author_url):
        author_url = ""
    query_text = clean_field(_first(record, "query", "query_text", "search_query", "搜索词"), 500)
    qid = str(_first(record, "query_id", "queryId") or "").strip()
    if not qid and query_text:
        qid = query_id(query_text)

    source = canonical_source(_first(record, "source", "channel", "platform", "site", "来源"), url)
    kind = _normalize_kind(_first(record, "kind", "type", "lead_type", "类型"))
    published = _normalize_published_at(_first(record, "published_at", "date", "published", "time", "发布时间"), now)
    language = detect_language(f"{title} {snippet}")
    if language == "unknown":
        language = "zh" if "zh" in (config.get("target", {}).get("languages") or []) else "en"
    status = _normalize_status(record.get("status"))
    notes = clean_multiline(record.get("notes", ""), 4000)

    extracted = extract_contacts(f"{title}\n{snippet}", config)
    explicit = _explicit_contacts(record)
    contacts = merge_contacts(extracted, explicit)

    lid = lead_id(url, title, author, kind, source)
    lead: dict[str, Any] = {
        "id": lid,
        "kind": kind,
        "title": title,
        "url": url,
        "url_raw": url_raw,
        "snippet": snippet,
        "author": author,
        "author_url": author_url,
        "published_at": published,
        "source": source,
        "sources": [source],
        "language": language,
        "query": query_text,
        "queries": [query_text] if query_text else [],
        "query_ids": [qid] if qid else [],
        "contacts": contacts,
        "matched_keywords": [],
        "matched_intent": [],
        "score": 0,
        "grade": "C",
        "score_reasons": [],
        "review": {
            "verdict": "unreviewed",
            "reason": "",
            "urgency": "unknown",
            "reply": "",
            "reviewer": "",
            "reviewed_at": "",
        },
        "draft": "",
        "draft_language": "",
        "status": status,
        "notes": notes,
        "enrichment": {},
        "first_seen_at": to_iso(now),
        "last_seen_at": to_iso(now),
        "updated_at": to_iso(now),
    }
    score_lead(lead, config, now=now)
    return lead


def _add_unique(target: list[Any], values: Any) -> None:
    if values is None:
        return
    if not isinstance(values, (list, tuple, set)):
        values = [values]
    for value in values:
        if value not in ("", None) and value not in target:
            target.append(value)


def _merge_review(old: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    merged = dict(old or {})
    for key, value in (new or {}).items():
        if value and not merged.get(key):
            merged[key] = value
    return merged


def upsert_lead(
    leads: list[dict[str, Any]],
    by_id: dict[str, dict[str, Any]],
    record: dict[str, Any],
    config: dict[str, Any],
    now: datetime | None = None,
) -> tuple[dict[str, Any], str]:
    now = now or now_utc()
    new = normalize_record(record, config, now=now)
    lid = new["id"]
    old = by_id.get(lid)
    if old is None:
        leads.append(new)
        by_id[lid] = new
        return new, "added"

    # Keep the richer/more trustworthy primary fields while retaining all
    # provenance and human/review state.
    if not old.get("title") or len(new["title"]) > len(old.get("title", "")) + 12:
        old["title"] = new["title"]
    if not old.get("snippet") or len(new["snippet"]) > len(old.get("snippet", "")) + 20:
        old["snippet"] = new["snippet"]
    if not old.get("author"):
        old["author"] = new["author"]
    if not old.get("author_url"):
        old["author_url"] = new["author_url"]
    if not old.get("published_at"):
        old["published_at"] = new["published_at"]
    elif new.get("published_at"):
        old["published_at"] = _newer_date(old["published_at"], new["published_at"], now)
    if old.get("language") in {"", "unknown"}:
        old["language"] = new.get("language", old.get("language", "unknown"))
    if old.get("kind") not in C.KINDS:
        old["kind"] = new.get("kind", "demand")
    if not old.get("url"):
        old["url"] = new.get("url", "")
    if not old.get("url_raw"):
        old["url_raw"] = new.get("url_raw", "")
    if not old.get("query") and new.get("query"):
        old["query"] = new["query"]
    if not old.get("notes") and new.get("notes"):
        old["notes"] = new["notes"]
    if not old.get("source") or channel_trust(new.get("source", "")) > channel_trust(old.get("source", "")):
        old["source"] = new.get("source", old.get("source", "web"))

    _add_unique(old.setdefault("sources", []), new.get("sources") or [new.get("source")])
    _add_unique(old.setdefault("queries", []), new.get("queries") or [])
    _add_unique(old.setdefault("query_ids", []), new.get("query_ids") or [])
    old["contacts"] = merge_contacts(old.get("contacts"), new.get("contacts"))
    old["review"] = _merge_review(old.get("review") or {}, new.get("review") or {})
    old["status"] = old.get("status") or new.get("status", "new")
    old["last_seen_at"] = to_iso(now)
    old["updated_at"] = to_iso(now)
    score_lead(old, config, now=now)
    return old, "updated"


def ingest_records(
    leads: list[dict[str, Any]],
    records: list[dict[str, Any]],
    config: dict[str, Any],
    now: datetime | None = None,
) -> dict[str, Any]:
    """Batch-ingest loosely-shaped records, returning counts and errors."""
    now = now or now_utc()
    by_id = {lead.get("id"): lead for lead in leads if lead.get("id")}
    added = 0
    updated = 0
    errors: list[dict[str, Any]] = []
    ids: list[str] = []
    succeeded_indices: list[int] = []
    items: list[dict[str, Any]] = []
    for index, record in enumerate(records):
        try:
            lead, action = upsert_lead(leads, by_id, record, config, now=now)
            if action == "added":
                added += 1
            else:
                updated += 1
            ids.append(lead["id"])
            succeeded_indices.append(index)
            items.append({
                "id": lead["id"],
                "action": action,
                "title": lead.get("title", ""),
                "score": lead.get("score", 0),
                "grade": lead.get("grade", "C"),
            })
        except Exception as exc:  # one bad row must not abort a whole import
            errors.append({
                "index": index,
                "error": str(exc),
                "title": str(record.get("title") or "")[:80] if isinstance(record, dict) else "",
            })
    return {
        "added": added,
        "updated": updated,
        "skipped": len(records) - added - updated,
        "errors": errors[:30],
        "error_count": len(errors),
        "ids": ids,
        "succeeded_indices": succeeded_indices,
        "items": items,
    }


def apply_contacts(lead: dict[str, Any], contacts: dict[str, Any], config: dict[str, Any], now: datetime | None = None) -> dict[str, Any]:
    lead["contacts"] = merge_contacts(lead.get("contacts"), contacts)
    lead["updated_at"] = to_iso(now or now_utc())
    score_lead(lead, config, now=now or now_utc())
    return lead


def lead_contact_summary(lead: dict[str, Any]) -> str:
    contacts = lead.get("contacts") or {}
    parts: list[str] = []
    if contacts.get("emails"):
        parts.append("邮箱 " + ", ".join(contacts["emails"][:3]))
    if contacts.get("phones"):
        parts.append("电话 " + ", ".join(contacts["phones"][:3]))
    if contacts.get("wechat"):
        parts.append("微信 " + ", ".join(contacts["wechat"][:3]))
    if contacts.get("telegram"):
        parts.append("Telegram " + ", ".join(contacts["telegram"][:3]))
    if contacts.get("whatsapp"):
        parts.append("WhatsApp " + ", ".join(contacts["whatsapp"][:3]))
    return "；".join(parts) if parts else "未发现公开联系方式"


def lead_reply(lead: dict[str, Any]) -> str:
    review = lead.get("review") or {}
    return str(review.get("reply") or lead.get("draft") or "").strip()


def lead_public_dict(lead: dict[str, Any], *, include_internal: bool = True) -> dict[str, Any]:
    """A report/API-friendly view of a lead."""
    contacts = lead.get("contacts") or empty_contacts()
    review = lead.get("review") or {}
    result: dict[str, Any] = {
        "id": lead.get("id", ""),
        "kind": lead.get("kind", "demand"),
        "title": lead.get("title", ""),
        "url": lead.get("url", ""),
        "snippet": lead.get("snippet", ""),
        "author": lead.get("author", ""),
        "author_url": lead.get("author_url", ""),
        "published_at": lead.get("published_at", ""),
        "source": lead.get("source", ""),
        "source_label": source_label(str(lead.get("source") or "")),
        "language": lead.get("language", "unknown"),
        "contacts": {key: list(contacts.get(key) or []) for key in CONTACT_KEYS},
        "score": int(lead.get("score", 0) or 0),
        "grade": lead.get("grade", "C"),
        "score_reasons": list(lead.get("score_reasons") or []),
        "matched_keywords": list(lead.get("matched_keywords") or []),
        "matched_intent": list(lead.get("matched_intent") or []),
        "status": lead.get("status", "new"),
        "notes": lead.get("notes", ""),
        "draft": lead.get("draft", ""),
        "reply": str(review.get("reply") or ""),
        "review": {
            "verdict": review.get("verdict", "unreviewed"),
            "reason": review.get("reason", ""),
            "urgency": review.get("urgency", "unknown"),
            "reviewer": review.get("reviewer", ""),
            "reviewed_at": review.get("reviewed_at", ""),
        },
        "queries": list(lead.get("queries") or []),
        "query_ids": list(lead.get("query_ids") or []),
        "sources": list(lead.get("sources") or []),
        "first_seen_at": lead.get("first_seen_at", ""),
        "last_seen_at": lead.get("last_seen_at", ""),
        "updated_at": lead.get("updated_at", ""),
        "enrichment": lead.get("enrichment", {}),
    }
    if include_internal:
        result["signals"] = lead.get("signals", {})
    return result


def find_lead(leads: list[dict[str, Any]], lid: str) -> dict[str, Any] | None:
    for lead in leads:
        if lead.get("id") == lid:
            return lead
    return None


def sort_leads(leads: list[dict[str, Any]], *, include_rejected: bool = True) -> list[dict[str, Any]]:
    def key(lead: dict[str, Any]):
        review = lead.get("review") or {}
        rejected = review.get("verdict") == "reject"
        status = lead.get("status")
        active = 0 if status not in {"ignored", "won"} else 1
        return (1 if rejected and not include_rejected else 0, 1 if rejected else 0, active, -int(lead.get("score", 0) or 0))

    return sorted(leads, key=key)


def update_lead_fields(
    lead: dict[str, Any],
    config: dict[str, Any],
    *,
    status: str | None = None,
    notes: str | None = None,
    append_note: str | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    now = now or now_utc()
    if status is not None:
        s = str(status).strip().lower()
        if s not in C.STATUSES:
            raise ValueError("status 必须是：" + " / ".join(C.STATUSES))
        lead["status"] = s
    if notes is not None:
        lead["notes"] = clean_multiline(notes, 4000)
    if append_note:
        previous = (lead.get("notes") or "").strip()
        addition = clean_multiline(append_note, 1000)
        lead["notes"] = (previous + "\n" + addition).strip() if previous else addition
    lead["updated_at"] = to_iso(now)
    return lead


def annotate_lead(
    lead: dict[str, Any],
    config: dict[str, Any],
    *,
    verdict: str,
    reason: str | None = None,
    urgency: str = "unknown",
    reply: str | None = None,
    reviewer: str = "",
    now: datetime | None = None,
) -> dict[str, Any]:
    now = now or now_utc()
    v = str(verdict or "").strip().lower()
    if v not in C.VERDICTS or v == "unreviewed":
        raise ValueError("verdict 必须是 qualified / maybe / reject。")
    urgency = str(urgency or "unknown").lower()
    if urgency not in C.URGENCY_LEVELS:
        urgency = "unknown"
    review = lead.setdefault("review", {})
    review["verdict"] = v
    if reason is not None:
        review["reason"] = clean_field(reason, 2000)
    review["urgency"] = urgency
    if reply is not None:
        review["reply"] = clean_multiline(reply, 4000)
    if reviewer:
        review["reviewer"] = clean_field(reviewer, 120)
    review["reviewed_at"] = to_iso(now)
    lead["updated_at"] = to_iso(now)
    return lead


def annotate_reply(lead: dict[str, Any], reply: str, now: datetime | None = None) -> dict[str, Any]:
    review = lead.setdefault("review", {})
    review["reply"] = clean_multiline(reply, 4000)
    review["reviewed_at"] = to_iso(now or now_utc())
    lead["updated_at"] = to_iso(now or now_utc())
    return lead


def lead_stats(leads: list[dict[str, Any]], history: dict[str, Any] | None = None) -> dict[str, Any]:
    by_grade = {k: 0 for k in ("A", "B", "C")}
    by_status = {k: 0 for k in C.STATUSES}
    by_verdict = {k: 0 for k in C.VERDICTS}
    by_kind = {k: 0 for k in C.KINDS}
    by_source: dict[str, int] = {}
    with_contacts = 0
    recent = 0
    now = now_utc()
    for lead in leads:
        by_grade[lead.get("grade", "C")] = by_grade.get(lead.get("grade", "C"), 0) + 1
        by_status[lead.get("status", "new")] = by_status.get(lead.get("status", "new"), 0) + 1
        verdict = (lead.get("review") or {}).get("verdict", "unreviewed")
        by_verdict[verdict] = by_verdict.get(verdict, 0) + 1
        by_kind[lead.get("kind", "demand")] = by_kind.get(lead.get("kind", "demand"), 0) + 1
        src = lead.get("source", "web")
        by_source[src] = by_source.get(src, 0) + 1
        if has_contact(lead):
            with_contacts += 1
        seen_days = days_since(lead.get("first_seen_at"), now=now)
        if seen_days is not None and seen_days <= 7:
            recent += 1
    top_sources = sorted(by_source.items(), key=lambda kv: (-kv[1], kv[0]))[:8]
    outcome = {
        "total": len(leads),
        "by_grade": by_grade,
        "by_status": by_status,
        "by_verdict": by_verdict,
        "by_kind": by_kind,
        "by_source": by_source,
        "top_sources": [{"source": s, "label": source_label(s), "count": c} for s, c in top_sources],
        "with_contacts": with_contacts,
        "new_in_7_days": recent,
    }
    if history is not None:
        queries = history.get("queries") or {}
        outcome["queries"] = {
            "planned": len(queries),
            "done": sum(1 for q in queries.values() if q.get("last_run_at")),
        }
    return outcome


def stats_lines(stats: dict[str, Any]) -> list[str]:
    lines = [
        f"总线索：{stats.get('total', 0)}",
        "评级：" + " / ".join(f"{k} {v}" for k, v in (stats.get("by_grade") or {}).items()),
        "状态：" + " / ".join(f"{C.STATUS_LABELS.get(k, k)} {v}" for k, v in (stats.get("by_status") or {}).items()),
        "复核：" + " / ".join(f"{C.VERDICT_LABELS.get(k, k)} {v}" for k, v in (stats.get("by_verdict") or {}).items()),
        f"已发现公开联系方式：{stats.get('with_contacts', 0)}",
        f"近 7 天新增：{stats.get('new_in_7_days', 0)}",
    ]
    if stats.get("queries"):
        q = stats["queries"]
        lines.append(f"搜索查询：已完成 {q.get('done', 0)} / 计划 {q.get('planned', 0)}")
    return lines
