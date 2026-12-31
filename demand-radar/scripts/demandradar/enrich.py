"""Optional public-page enrichment (contacts and page description).

This module fetches one public page per lead, checks robots.txt when enabled
and extracts only contact data that is visibly published on that page.  It
does not log in, bypass paywalls, execute JavaScript or crawl recursively.
"""
from __future__ import annotations

import re
import ipaddress
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from html.parser import HTMLParser
from typing import Any

from . import constants as C
from .leads import CONTACT_KEYS, apply_contacts, empty_contacts, merge_contacts
from .scoring import has_contact, score_lead
from .utils import (
    channel_trust,
    collapse_ws,
    days_since,
    detect_language,
    now_utc,
    to_iso,
)

DEFAULT_UA = "DemandRadar/1.0 (local lead research; respects robots.txt)"
BLOCK_TAGS = {
    "p", "div", "section", "article", "header", "footer", "main", "aside",
    "br", "li", "ul", "ol", "tr", "td", "th", "h1", "h2", "h3", "h4", "h5", "h6",
    "blockquote", "pre",
}

# robots.txt rules are per origin, but allow/disallow depends on the full path.
_ROBOTS_CACHE: dict[tuple[str, str, bool, str], tuple[bool, str]] = {}


class UnsafeURLError(ValueError):
    """Raised when a URL would make the local fetcher contact a private host."""


def _is_public_address(address: str) -> bool:
    try:
        ip = ipaddress.ip_address(str(address).split("%", 1)[0])
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return bool(ip.is_global)


def validate_fetch_url(url: str, *, allow_private: bool = False) -> None:
    """Allow only http(s) URLs that resolve exclusively to public addresses.

    Search results are untrusted.  Without this check, a crafted lead URL could
    make ``enrich`` request localhost, the LAN, or a cloud metadata endpoint.
    """
    try:
        parts = urllib.parse.urlsplit(str(url or "").strip())
        host = (parts.hostname or "").rstrip(".").lower()
        port = parts.port
    except ValueError as exc:
        raise UnsafeURLError("URL 无法解析") from exc
    if parts.scheme.lower() not in {"http", "https"} or not host:
        raise UnsafeURLError("仅支持带主机名的 http/https 链接")
    if parts.username is not None or parts.password is not None:
        raise UnsafeURLError("出于安全原因，不抓取带账号密码的 URL")
    if allow_private:
        return
    if host == "localhost" or host.endswith(".localhost") or host.endswith(".local") or host.endswith(".internal"):
        raise UnsafeURLError("禁止抓取本机或内网地址")
    try:
        ip = ipaddress.ip_address(host)
        addresses = [str(ip)]
    except ValueError:
        try:
            infos = socket.getaddrinfo(host, port or (443 if parts.scheme.lower() == "https" else 80), type=socket.SOCK_STREAM)
        except (socket.gaierror, OSError, UnicodeError) as exc:
            raise UnsafeURLError("无法解析目标主机") from exc
        addresses = sorted({str(info[4][0]) for info in infos if info[4]})
        if not addresses:
            raise UnsafeURLError("无法解析目标主机")
    if not all(_is_public_address(address) for address in addresses):
        raise UnsafeURLError("禁止抓取本机、内网或保留地址")


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    def __init__(self, allow_private: bool = False) -> None:
        super().__init__()
        self.allow_private = allow_private

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[override]
        target = urllib.parse.urljoin(req.full_url, newurl)
        validate_fetch_url(target, allow_private=self.allow_private)
        return super().redirect_request(req, fp, code, msg, headers, target)


def _class_skip_tags() -> set[str]:
    return {"script", "style", "noscript", "svg"}


class _PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title_parts: list[str] = []
        self.text_parts: list[str] = []
        self.meta: dict[str, str] = {}
        self.mailto: list[str] = []
        self.tel: list[str] = []
        self.links: list[str] = []
        self._in_title = False
        self._skip_depth = 0
        self._text_len = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        attr = {k.lower(): (v or "") for k, v in attrs}
        if tag in _class_skip_tags():
            self._skip_depth += 1
            return
        if tag == "title":
            self._in_title = True
            return
        if tag == "meta":
            key = (attr.get("name") or attr.get("property") or attr.get("itemprop") or "").lower()
            content = attr.get("content", "")
            if key and content and key not in self.meta:
                self.meta[key] = content
            return
        if tag == "a":
            href = attr.get("href", "").strip()
            if href:
                self.links.append(href)
                low = href.lower()
                if low.startswith("mailto:"):
                    self.mailto.append(urllib.parse.unquote(href[7:].split("?", 1)[0]))
                elif low.startswith("tel:"):
                    self.tel.append(urllib.parse.unquote(href[4:]).strip())
                elif "t.me/" in low:
                    self.meta.setdefault("telegram_link", href)
                elif "wa.me/" in low:
                    self.meta.setdefault("whatsapp_link", href)
        if tag in BLOCK_TAGS:
            self._append_text(" ")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in _class_skip_tags():
            self._skip_depth = max(0, self._skip_depth - 1)
            return
        if tag == "title":
            self._in_title = False
        if tag in BLOCK_TAGS:
            self._append_text(" ")

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        if self._in_title:
            self.title_parts.append(data)
        else:
            self._append_text(data)

    def _append_text(self, data: str) -> None:
        if self._text_len >= 300_000:
            return
        text = data[: 300_000 - self._text_len]
        self.text_parts.append(text)
        self._text_len += len(text)

    def result(self) -> dict[str, Any]:
        title = collapse_ws("".join(self.title_parts))
        text = collapse_ws("".join(self.text_parts))
        description = (
            self.meta.get("description")
            or self.meta.get("og:description")
            or self.meta.get("twitter:description")
            or ""
        )
        return {
            "title": title,
            "description": collapse_ws(description),
            "text": text,
            "meta": self.meta,
            "mailto": self.mailto,
            "tel": self.tel,
            "links": self.links[:200],
        }


def parse_page(html_text: str) -> dict[str, Any]:
    parser = _PageParser()
    try:
        parser.feed(html_text or "")
        parser.close()
    except Exception:
        pass
    return parser.result()


def _decode_body(body: bytes, content_type: str) -> str:
    charset = ""
    m = re.search(r"charset\s*=\s*[\"']?([\w\-]+)", content_type or "", re.I)
    if m:
        charset = m.group(1)
    if not charset:
        head = body[:5000].decode("ascii", "ignore")
        m = re.search(r"charset\s*=\s*[\"']?([\w\-]+)", head, re.I)
        if m:
            charset = m.group(1)
    candidates = [charset, "utf-8", "gb18030", "latin-1"] if charset else ["utf-8", "gb18030", "latin-1"]
    seen: set[str] = set()
    for enc in candidates:
        enc = (enc or "").lower()
        if not enc or enc in seen:
            continue
        seen.add(enc)
        try:
            return body.decode(enc)
        except (LookupError, UnicodeDecodeError):
            continue
    return body.decode("utf-8", "replace")


def _request(
    url: str,
    *,
    timeout: int = 12,
    user_agent: str = DEFAULT_UA,
    max_bytes: int = 2_000_000,
    allow_private: bool = False,
    accept: str = "text/html,application/xhtml+xml;q=0.9,*/*;q=0.5",
) -> dict[str, Any]:
    try:
        validate_fetch_url(url, allow_private=allow_private)
    except UnsafeURLError as exc:
        return {"ok": False, "status": 0, "error": str(exc), "url": url}
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": user_agent,
            "Accept": accept,
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        },
    )
    opener = urllib.request.build_opener(_SafeRedirectHandler(allow_private=allow_private))
    try:
        with opener.open(req, timeout=timeout) as response:
            body = response.read(max_bytes + 1)
            truncated = len(body) > max_bytes
            if truncated:
                body = body[:max_bytes]
            return {
                "ok": True,
                "status": getattr(response, "status", 200),
                "final_url": response.geturl(),
                "content_type": response.headers.get("Content-Type", ""),
                "body": body,
                "truncated": truncated,
                "error": "",
            }
    except urllib.error.HTTPError as exc:
        return {
            "ok": False,
            "status": exc.code,
            "final_url": exc.geturl() if hasattr(exc, "geturl") else url,
            "content_type": exc.headers.get("Content-Type", "") if exc.headers else "",
            "body": b"",
            "error": f"HTTP {exc.code}",
        }
    except UnsafeURLError as exc:
        return {"ok": False, "status": 0, "error": str(exc), "url": url}
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return {"ok": False, "status": 0, "error": f"网络错误：{exc}", "url": url}


def robots_allowed(
    url: str,
    *,
    timeout: int = 8,
    user_agent: str = DEFAULT_UA,
    allow_private: bool = False,
) -> tuple[bool, str]:
    """Check robots.txt with a tiny per-origin cache.

    Missing/4xx robots.txt is treated as allowed (except 401/403/429);
    5xx or unreachable robots.txt is treated as disallowed to avoid silently
    turning a network failure into a bypass.  The host agent can still use
    its own web-fetch tool for such pages.
    """
    try:
        parts = urllib.parse.urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
    except ValueError:
        return False, "URL 解析失败"
    cache_key = (origin, user_agent, bool(allow_private), url)
    if cache_key in _ROBOTS_CACHE:
        return _ROBOTS_CACHE[cache_key]

    robots_url = origin + "/robots.txt"
    result = _request(
        robots_url,
        timeout=timeout,
        user_agent=user_agent,
        max_bytes=256_000,
        allow_private=allow_private,
        accept="text/plain,*/*;q=0.5",
    )
    status = int(result.get("status", 0) or 0)
    if result.get("ok") and status == 200:
        from urllib.robotparser import RobotFileParser

        text = _decode_body(result.get("body") or b"", result.get("content_type", ""))
        rp = RobotFileParser()
        rp.set_url(robots_url)
        rp.parse(text.splitlines())
        allowed = rp.can_fetch(user_agent, url)
        outcome = (bool(allowed), "robots" if allowed else "robots_disallow")
    elif result.get("ok"):
        outcome = (True, "no_robots")
    elif status in {401, 403, 429}:
        outcome = (False, f"robots_{status}")
    elif 400 <= status < 500:
        outcome = (True, f"robots_http_{status}")
    elif status >= 500:
        outcome = (False, f"robots_http_{status}")
    else:
        # DNS / connection / unsafe-host errors: fail closed for auto-enrich.
        outcome = (False, "robots_unreachable")
    _ROBOTS_CACHE[cache_key] = outcome
    return outcome


def enrich_one(
    lead: dict[str, Any],
    config: dict[str, Any],
    *,
    now: datetime | None = None,
    force: bool = False,
) -> dict[str, Any]:
    now = now or now_utc()
    url = str(lead.get("url") or "")
    privacy = config.get("privacy") or C.DEFAULT_PRIVACY
    allow_private = bool(privacy.get("allow_private_hosts", False))
    enrichment = {
        "attempted_at": to_iso(now),
        "status": "error",
        "note": "",
    }
    if not url:
        enrichment["note"] = "缺少 URL"
        lead["enrichment"] = enrichment
        return enrichment

    if privacy.get("respect_robots", True):
        allowed, reason = robots_allowed(url, allow_private=allow_private)
        if not allowed:
            enrichment.update({"status": "robots_blocked", "note": reason})
            lead["enrichment"] = enrichment
            lead["updated_at"] = to_iso(now)
            return enrichment

    result = _request(url, allow_private=allow_private)
    enrichment["http_status"] = result.get("status", 0)
    enrichment["final_url"] = result.get("final_url", url)
    if not result.get("ok"):
        status = "blocked" if result.get("status") in {401, 403, 429} else "error"
        enrichment.update({"status": status, "note": result.get("error", "")})
        lead["enrichment"] = enrichment
        lead["updated_at"] = to_iso(now)
        return enrichment

    content_type = str(result.get("content_type") or "").split(";", 1)[0].strip().lower()
    if content_type and not (
        content_type.startswith("text/")
        or content_type in {"application/xhtml+xml", "application/xml"}
    ):
        enrichment.update({"status": "unsupported", "note": f"不是可解析的网页内容：{content_type}"})
        lead["enrichment"] = enrichment
        lead["updated_at"] = to_iso(now)
        return enrichment

    html_text = _decode_body(result.get("body") or b"", result.get("content_type", ""))
    page = parse_page(html_text)
    combined_text = "\n".join(
        [
            page.get("title", ""),
            page.get("description", ""),
            page.get("text", ""),
            " ".join(page.get("mailto", [])),
            " ".join(page.get("tel", [])),
        ]
    )
    from .leads import extract_contacts

    contacts = extract_contacts(combined_text, config)

    # Explicit mailto:/tel: links are public contact details even when they are
    # not repeated in the visible text.
    extra = empty_contacts()
    extra["emails"].extend(page.get("mailto", []))
    extra["phones"].extend(page.get("tel", []))
    if privacy.get("allow_social", False):
        for href in page.get("links", []):
            low = href.lower()
            m = re.search(r"t\.me/([A-Za-z0-9_]{5,32})", low)
            if m:
                extra["telegram"].append(m.group(1))
            m = re.search(r"wa\.me/(\d{8,15})", low)
            if m:
                extra["whatsapp"].append(m.group(1))
    contacts = merge_contacts(contacts, extra)

    if page.get("title") and not lead.get("title"):
        lead["title"] = page["title"][:300]
    if not lead.get("snippet"):
        lead["snippet"] = (page.get("description") or page.get("text") or "")[:800]
    if not lead.get("language") or lead.get("language") == "unknown":
        lead["language"] = detect_language(f"{lead.get('title', '')} {lead.get('snippet', '')}")

    old_contacts = lead.get("contacts") or {}
    before = sum(len(old_contacts.get(k) or []) for k in CONTACT_KEYS)
    lead = apply_contacts(lead, contacts, config, now=now)
    after = sum(len((lead.get("contacts") or {}).get(k) or []) for k in CONTACT_KEYS)
    score_lead(lead, config, now=now)
    enrichment.update(
        {
            "status": "ok",
            "note": f"新增 {max(0, after - before)} 个公开联系方式" if after > before else "页面已读取，未新增联系方式",
            "page_title": page.get("title", "")[:200],
            "page_description": page.get("description", "")[:400],
            "text_length": len(page.get("text", "")),
            "truncated": bool(result.get("truncated")),
        }
    )
    lead["enrichment"] = enrichment
    lead["updated_at"] = to_iso(now)
    return enrichment


def select_enrichment_targets(
    leads: list[dict[str, Any]],
    *,
    ids: list[str] | None = None,
    limit: int = 5,
    force: bool = False,
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    if ids:
        wanted = set(ids)
        return [lead for lead in leads if lead.get("id") in wanted]
    now = now or now_utc()
    candidates: list[dict[str, Any]] = []
    for lead in leads:
        if not lead.get("url"):
            continue
        if (lead.get("review") or {}).get("verdict") == "reject":
            continue
        if lead.get("status") in {"ignored", "won"}:
            continue
        if has_contact(lead) and not force:
            continue
        attempted_at = (lead.get("enrichment") or {}).get("attempted_at")
        if attempted_at and not force:
            age = days_since(attempted_at, now=now)
            if age is not None and age < 7:
                continue
        candidates.append(lead)
    candidates.sort(key=lambda l: (-int(l.get("score", 0) or 0), l.get("id", "")))
    return candidates[: max(0, limit)]


def enrich_leads(
    leads: list[dict[str, Any]],
    config: dict[str, Any],
    *,
    ids: list[str] | None = None,
    limit: int = 5,
    force: bool = False,
    delay: float = 0.8,
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    targets = select_enrichment_targets(leads, ids=ids, limit=limit, force=force, now=now)
    results: list[dict[str, Any]] = []
    for index, lead in enumerate(targets):
        if index and delay > 0:
            time.sleep(delay)
        info = enrich_one(lead, config, now=now, force=force)
        results.append(
            {
                "id": lead.get("id", ""),
                "title": lead.get("title", ""),
                "status": info.get("status", ""),
                "note": info.get("note", ""),
                "contacts": lead.get("contacts") or {},
            }
        )
    return results
