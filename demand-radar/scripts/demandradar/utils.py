"""Small, dependency-free helpers shared by Demand Radar modules."""
from __future__ import annotations

import base64
import hashlib
import html
import json
import os
import re
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable

from . import constants as C

# ---------------------------------------------------------------------------
# Time
# ---------------------------------------------------------------------------
_DATE_FORMATS = [
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d",
    "%Y/%m/%d %H:%M:%S",
    "%Y/%m/%d %H:%M",
    "%Y/%m/%d",
    "%Y.%m.%d",
    "%Y年%m月%d日 %H:%M",
    "%Y年%m月%d日",
    "%b %d, %Y",
    "%B %d, %Y",
    "%d %b %Y",
    "%d %B %Y",
]


def now_utc() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def now_iso() -> str:
    return to_iso(now_utc())


def to_iso(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _from_timestamp(value: float) -> datetime | None:
    try:
        if value > 10_000_000_000:  # milliseconds
            value = value / 1000.0
        return datetime.fromtimestamp(value, tz=timezone.utc)
    except (OverflowError, OSError, ValueError):
        return None


def parse_datetime(value: Any, now: datetime | None = None) -> datetime | None:
    """Best-effort parser for dates encountered in search results.

    Returns a timezone-aware UTC datetime, or None.  Handles ISO/RFC strings,
    common Chinese formats, unix timestamps and simple relative expressions
    such as "3 days ago" / "3天前".
    """
    if value is None:
        return None
    now = now or now_utc()
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)

    if isinstance(value, (int, float)):
        return _from_timestamp(float(value))

    raw = str(value).strip()
    if not raw:
        return None

    if re.fullmatch(r"\d{10}(\.\d+)?|\d{13}", raw):
        return _from_timestamp(float(raw))

    low = raw.lower()

    # Relative expressions
    if low in {"just now", "刚刚", "now", "今天", "today"}:
        return now
    if low in {"昨天", "yesterday"}:
        return now - timedelta(days=1)
    if low in {"前天"}:
        return now - timedelta(days=2)

    m = re.search(r"(\d+)\s*(秒|分钟|分|小时|天|周|个月|月|年)\s*前", raw)
    if m:
        n = int(m.group(1))
        unit = m.group(2)
        deltas = {
            "秒": timedelta(seconds=n),
            "分钟": timedelta(minutes=n),
            "分": timedelta(minutes=n),
            "小时": timedelta(hours=n),
            "天": timedelta(days=n),
            "周": timedelta(weeks=n),
            "个月": timedelta(days=30 * n),
            "月": timedelta(days=30 * n),
            "年": timedelta(days=365 * n),
        }
        return now - deltas[unit]

    m = re.search(
        r"(\d+)\s*(second|sec|minute|min|hour|day|week|month|year)s?\s+ago",
        low,
    )
    if m:
        n = int(m.group(1))
        unit = m.group(2)
        if unit in {"second", "sec"}:
            return now - timedelta(seconds=n)
        if unit in {"minute", "min"}:
            return now - timedelta(minutes=n)
        if unit == "hour":
            return now - timedelta(hours=n)
        if unit == "day":
            return now - timedelta(days=n)
        if unit == "week":
            return now - timedelta(weeks=n)
        if unit == "month":
            return now - timedelta(days=30 * n)
        if unit == "year":
            return now - timedelta(days=365 * n)

    # ISO strings (including a trailing Z)
    iso = raw
    if iso.endswith("Z") or iso.endswith("z"):
        iso = iso[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(iso)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        pass

    # RFC 2822 and similar
    try:
        from email.utils import parsedate_to_datetime

        dt = parsedate_to_datetime(raw)
        if dt is not None:
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
    except (TypeError, ValueError, IndexError):
        pass

    # Common plain formats
    cleaned = raw.replace("T", " ").strip()
    for fmt in _DATE_FORMATS:
        try:
            dt = datetime.strptime(cleaned, fmt)
            return dt.replace(tzinfo=timezone.utc)
        except ValueError:
            continue

    # Month/day without year, e.g. "12月18日"
    m = re.search(r"(\d{1,2})月(\d{1,2})日", raw)
    if m:
        month, day = int(m.group(1)), int(m.group(2))
        try:
            dt = datetime(now.year, month, day, tzinfo=timezone.utc)
        except ValueError:
            return None
        if dt > now + timedelta(days=1):
            try:
                dt = dt.replace(year=now.year - 1)
            except ValueError:
                return None
        return dt

    return None


def days_since(value: Any, now: datetime | None = None) -> float | None:
    dt = parse_datetime(value, now=now)
    if dt is None:
        return None
    now = now or now_utc()
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    return max(0.0, (now - dt).total_seconds() / 86400.0)


def display_date(value: Any) -> str:
    dt = parse_datetime(value)
    if dt is None:
        return str(value or "").strip()
    # Chinese-facing UI/report: show local date in UTC+8 when possible.
    try:
        from zoneinfo import ZoneInfo

        return dt.astimezone(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d")
    except Exception:
        # Windows Python does not ship the IANA tz database.  Asia/Shanghai is
        # a stable UTC+8 zone without DST, so this fallback stays accurate.
        return dt.astimezone(timezone(timedelta(hours=8))).strftime("%Y-%m-%d")


# ---------------------------------------------------------------------------
# Text
# ---------------------------------------------------------------------------
_WS_RE = re.compile(r"\s+")
_TAG_RE = re.compile(r"<[^>]+>")
_SCRIPT_RE = re.compile(r"<(script|style|noscript)\b[^>]*>.*?</\1\s*>", re.I | re.S)
_CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")


def collapse_ws(text: str) -> str:
    return _WS_RE.sub(" ", text).strip()


def strip_html(text: Any, limit: int | None = None) -> str:
    if text is None:
        return ""
    s = str(text)
    s = _SCRIPT_RE.sub(" ", s)
    s = _TAG_RE.sub(" ", s)
    s = html.unescape(s)
    s = s.replace("\u00a0", " ")
    s = collapse_ws(s)
    if limit and len(s) > limit:
        s = s[: max(0, limit - 1)].rstrip() + "…"
    return s


def clean_field(value: Any, limit: int) -> str:
    return strip_html(value, limit=limit)


def clean_multiline(value: Any, limit: int) -> str:
    """Strip unsafe markup but keep intentional paragraph breaks."""
    if value is None:
        return ""
    s = _SCRIPT_RE.sub(" ", str(value))
    s = _TAG_RE.sub(" ", s)
    s = html.unescape(s).replace("\r\n", "\n").replace("\r", "\n").replace("\u00a0", " ")
    lines = [collapse_ws(line) for line in s.split("\n")]
    cleaned = "\n".join(lines).strip()
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    if limit and len(cleaned) > limit:
        cleaned = cleaned[: max(0, limit - 1)].rstrip() + "…"
    return cleaned


def truncate(text: str, limit: int, suffix: str = "…") -> str:
    if len(text) <= limit:
        return text
    return text[: max(0, limit - len(suffix))].rstrip() + suffix


def has_cjk(text: str) -> bool:
    return bool(_CJK_RE.search(text or ""))


def contains_term(text: str, term: Any) -> bool:
    """Case-insensitive term match that avoids substring hits inside words.

    Chinese has no spaces between words, so CJK terms keep substring matching.
    For Latin/digit edges, require an ASCII word boundary: the keyword ``AI``
    must not match ``email`` or ``training``.  Mixed terms such as ``AI客服``
    still work because only the ASCII edge is bounded.
    """
    needle = str(term or "").strip().lower()
    if not needle:
        return False
    haystack = str(text or "").lower()
    left = r"(?<![a-z0-9])" if re.match(r"[a-z0-9]", needle) else ""
    right = r"(?![a-z0-9])" if re.search(r"[a-z0-9]$", needle) else ""
    return bool(re.search(left + re.escape(needle) + right, haystack))


def detect_language(text: str) -> str:
    if not text:
        return "unknown"
    cjk = len(_CJK_RE.findall(text))
    latin = len(re.findall(r"[A-Za-z]", text))
    if cjk >= 2 and cjk * 3 >= max(1, latin):
        return "zh"
    if latin >= 2:
        return "en"
    return "zh" if cjk else "unknown"


def normalize_languages(values: Any) -> list[str]:
    if values is None:
        return []
    if isinstance(values, str):
        values = re.split(r"[,，;；\s]+", values)
    elif not isinstance(values, (list, tuple, set)):
        values = [values]
    out: list[str] = []
    aliases = {
        "zh": "zh", "cn": "zh", "中文": "zh", "汉语": "zh", "chinese": "zh",
        "en": "en", "english": "en", "英文": "en", "英语": "en",
    }
    for value in values or []:
        key = str(value).strip().lower()
        if not key:
            continue
        if key in aliases:
            canonical = aliases[key]
        else:
            # Unknown language: preserve a short code so custom queries still
            # work, but the built-in templates are only generated for zh/en.
            canonical = key[:12]
        if canonical not in out:
            out.append(canonical)
    return out


def split_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        items: Iterable[Any] = value
    else:
        items = re.split(r"[,，;；\n]+", str(value))
    out: list[str] = []
    for item in items:
        s = str(item).strip()
        if s and s not in out:
            out.append(s)
    return out


def unique_preserve(items: Iterable[Any]) -> list[Any]:
    seen: set[str] = set()
    out: list[Any] = []
    for item in items:
        key = json.dumps(item, ensure_ascii=False, sort_keys=True, default=str)
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out


# ---------------------------------------------------------------------------
# URLs and IDs
# ---------------------------------------------------------------------------
_TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "gclid", "fbclid", "yclid", "mc_cid", "mc_eid", "igshid", "msclkid",
    "spm", "from_source", "share_from", "share_medium",
}


def _try_decode_bing(url: str) -> str:
    try:
        parts = urllib.parse.urlsplit(url)
        if parts.netloc.endswith("bing.com") and parts.path in {"/ck/a", "/ck/a/"}:
            qs = urllib.parse.parse_qs(parts.query)
            u = (qs.get("u") or [""])[0]
            if u.startswith("a1"):
                payload = u[2:]
                payload += "=" * (-len(payload) % 4)
                decoded = base64.urlsafe_b64decode(payload).decode("utf-8", "ignore")
                if decoded.startswith(("http://", "https://")):
                    return decoded
    except Exception:
        pass
    return url


def _try_decode_google(url: str) -> str:
    try:
        parts = urllib.parse.urlsplit(url)
        if parts.netloc.endswith("google.com") and parts.path == "/url":
            qs = urllib.parse.parse_qs(parts.query)
            u = (qs.get("q") or [""])[0]
            if u.startswith(("http://", "https://")):
                return u
    except Exception:
        pass
    return url


def normalize_url(url: Any) -> str:
    if not url:
        return ""
    s = html.unescape(str(url)).strip()
    if s.startswith("//"):
        s = "https:" + s
    if not re.match(r"^https?://", s, re.I):
        if re.match(r"^[\w.-]+\.[a-z]{2,}(/.*)?$", s, re.I):
            s = "https://" + s
        else:
            return s

    s = _try_decode_bing(_try_decode_google(s))
    try:
        parts = urllib.parse.urlsplit(s)
    except ValueError:
        return s

    scheme = parts.scheme.lower()
    if scheme not in {"http", "https"}:
        return s
    host = (parts.hostname or "").lower().rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    if parts.port and parts.port not in {80, 443}:
        host = f"{host}:{parts.port}"
    path = re.sub(r"/{2,}", "/", parts.path or "/")
    if path != "/":
        path = path.rstrip("/")

    pairs = urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
    pairs = [(k, v) for k, v in pairs if k.lower() not in _TRACKING_PARAMS]
    query = urllib.parse.urlencode(pairs, doseq=True)
    return urllib.parse.urlunsplit((scheme, host, path, query, ""))


def is_http_url(url: Any) -> bool:
    """Return True only for absolute http(s) URLs with a hostname."""
    try:
        parts = urllib.parse.urlsplit(str(url or ""))
        return parts.scheme.lower() in {"http", "https"} and bool(parts.hostname)
    except ValueError:
        return False


def domain_of(url: str) -> str:
    try:
        host = urllib.parse.urlsplit(url).hostname or ""
        return host.lower().rstrip(".").removeprefix("www.")
    except ValueError:
        return ""


def detect_channel_from_url(url: str) -> str:
    host = domain_of(url)
    if not host:
        return "web"
    for domain, channel in C.DOMAIN_TO_CHANNEL.items():
        if host == domain or host.endswith("." + domain):
            return channel
    return "web"


def canonical_source(value: Any, url: str = "") -> str:
    if value is not None:
        s = str(value).strip().lower()
        if s:
            # Search tools often label every result "web"/"google"/"bing".
            # When the result URL carries a more specific platform, prefer it.
            generic = {"web", "google", "bing", "baidu", "search", "搜索引擎", "全网", "搜索"}
            if s in generic:
                detected = detect_channel_from_url(url)
                return detected if detected != "web" else "web"
            if s in C.SOURCE_ALIASES:
                mapped = C.SOURCE_ALIASES[s]
                if mapped == "web":
                    detected = detect_channel_from_url(url)
                    return detected if detected != "web" else "web"
                return mapped
            if s in C.CHANNELS:
                return s
            if re.match(r"^https?://", s):
                return detect_channel_from_url(s)
            # A bare domain or a platform name with extra whitespace
            clean = s.removeprefix("www.").strip("/")
            if clean in C.DOMAIN_TO_CHANNEL:
                return C.DOMAIN_TO_CHANNEL[clean]
            if "." in clean:
                for domain, channel in C.DOMAIN_TO_CHANNEL.items():
                    if clean == domain or clean.endswith("." + domain):
                        return channel
            # Keep an unrecognised label rather than silently losing it.
            return s[:30]
    return detect_channel_from_url(url)


def source_label(source: str) -> str:
    meta = C.CHANNELS.get(source)
    if meta:
        return meta["label"]
    if not source:
        return "未知来源"
    return source


def channel_trust(source: str) -> int:
    meta = C.CHANNELS.get(source)
    if meta:
        return int(meta.get("trust", 6))
    return 6


def source_kind(source: str) -> str:
    meta = C.CHANNELS.get(source)
    return meta.get("kind", "web") if meta else "web"


def sha_id(prefix: str, *parts: Any, length: int = 12) -> str:
    raw = "\x1f".join(str(p or "") for p in parts)
    digest = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:length]
    return f"{prefix}{digest}"


def lead_id(normalized_url: str, title: str, author: str, kind: str, source: str) -> str:
    # URLs are the strongest identity.  When a URL is missing, fall back to
    # title + author + kind + source so repeated imports still dedupe.
    if normalized_url:
        ident = normalized_url
    else:
        ident = "|".join([title.strip().lower(), author.strip().lower(), kind, source])
    return sha_id("ld_", ident)


def query_id(query: str) -> str:
    return sha_id("q_", " ".join(query.lower().split()), length=10)


def maybe_normalize_language_code(value: Any) -> str:
    vals = normalize_languages([value])
    return vals[0] if vals else ""


# ---------------------------------------------------------------------------
# JSON and filesystem
# ---------------------------------------------------------------------------
def read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    with open(path, "r", encoding="utf-8-sig") as f:
        return json.load(f)


def atomic_write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def safe_json_for_html(data: Any) -> str:
    s = json.dumps(data, ensure_ascii=False, default=str)
    return (
        s.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path
