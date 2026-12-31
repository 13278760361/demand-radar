"""Configuration loading, validation and example profiles."""
from __future__ import annotations

import copy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import constants as C
from .utils import (
    canonical_source,
    normalize_languages,
    now_iso,
    read_json,
    split_list,
    unique_preserve,
)


class ConfigError(Exception):
    """Raised when the product profile is missing or invalid."""


def default_config() -> dict[str, Any]:
    return {
        "version": 1,
        "product": {
            "name": "",
            "description": "",
            "value_proposition": "",
            "website": "",
            "pricing": "",
        },
        "target": {
            "customer_profile": "",
            "regions": [],
            "languages": ["zh", "en"],
            "industry_keywords": [],
            "keywords": [],
            "pain_points": [],
            "competitors": [],
            "exclude_keywords": [],
        },
        "channels": [],
        "custom_queries": [],
        "outreach": copy.deepcopy(C.DEFAULT_OUTREACH),
        "scoring": copy.deepcopy(C.DEFAULT_SCORING),
        "privacy": copy.deepcopy(C.DEFAULT_PRIVACY),
        "query_plan": copy.deepcopy(C.DEFAULT_QUERY_PLAN),
        "created_at": "",
        "updated_at": "",
    }


def _deep_merge(base: Any, override: Any) -> Any:
    if isinstance(base, dict) and isinstance(override, dict):
        merged = copy.deepcopy(base)
        for key, value in override.items():
            merged[key] = _deep_merge(base.get(key), value)
        return merged
    return copy.deepcopy(override)


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _as_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _as_bool(value: Any, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on", "是"}
    return bool(value)


def normalize_config(raw: dict[str, Any] | None) -> dict[str, Any]:
    """Merge with defaults and coerce user-edited values into stable types."""
    config = _deep_merge(default_config(), _as_dict(raw))

    config["product"] = {
        str(k): ("" if v is None else str(v).strip())
        for k, v in _as_dict(config.get("product")).items()
    }
    for key in ("name", "description", "value_proposition", "website", "pricing"):
        config["product"].setdefault(key, "")

    target = _as_dict(config.get("target"))
    for key in ("regions", "industry_keywords", "keywords", "pain_points", "competitors", "exclude_keywords"):
        target[key] = split_list(target.get(key, []))
    target["languages"] = normalize_languages(target.get("languages") or ["zh", "en"]) or ["zh", "en"]
    target["customer_profile"] = str(target.get("customer_profile") or "").strip()
    config["target"] = target

    channels: list[str] = []
    for value in split_list(config.get("channels", [])):
        cid = canonical_source(value)
        if cid and cid not in channels:
            channels.append(cid)
    config["channels"] = channels

    custom: list[dict[str, str]] = []
    for item in config.get("custom_queries") or []:
        if isinstance(item, str):
            q, mode = item.strip(), "demand"
        elif isinstance(item, dict):
            q = str(item.get("query") or "").strip()
            mode = str(item.get("mode") or "demand").strip().lower()
        else:
            continue
        if not q:
            continue
        if mode not in C.KINDS:
            mode = "demand"
        custom.append({"query": q, "mode": mode})
    config["custom_queries"] = unique_preserve(custom)

    outreach = _as_dict(config.get("outreach"))
    lang = str(outreach.get("language") or "auto").lower()
    if lang not in {"auto", "zh", "en"}:
        lang = "auto"
    outreach["language"] = lang
    try:
        outreach["max_chars"] = max(80, min(2000, int(outreach.get("max_chars", 220))))
    except (TypeError, ValueError):
        outreach["max_chars"] = 220
    config["outreach"] = outreach

    plan = _as_dict(config.get("query_plan"))
    max_limit = max(1, _as_int(plan.get("max_limit", 200), 200))
    try:
        default_limit = int(plan.get("default_limit", 24) or 24)
    except (TypeError, ValueError):
        default_limit = 24
    plan["max_limit"] = max_limit
    plan["default_limit"] = max(1, min(max_limit, default_limit))
    config["query_plan"] = plan

    scoring = _as_dict(config.get("scoring"))
    for key in ("grade_a", "grade_b"):
        scoring[key] = _as_int(scoring.get(key, C.DEFAULT_SCORING[key]), C.DEFAULT_SCORING[key])
    for group in ("demand_weights", "company_weights"):
        weights = _as_dict(scoring.get(group))
        defaults = C.DEFAULT_SCORING[group]
        cleaned: dict[str, int] = {}
        for key, default in defaults.items():
            try:
                cleaned[key] = max(0, int(weights.get(key, default)))
            except (TypeError, ValueError):
                cleaned[key] = default
        scoring[group] = cleaned
    config["scoring"] = scoring

    privacy = _as_dict(config.get("privacy"))
    for key, default in C.DEFAULT_PRIVACY.items():
        privacy[key] = _as_bool(privacy.get(key, default), bool(default))
    config["privacy"] = privacy

    return config


def validate_config(config: dict[str, Any], mode: str | None = None) -> list[str]:
    """Raise ConfigError for blocking problems; return non-blocking warnings."""
    missing: list[str] = []
    product = config.get("product") or {}
    target = config.get("target") or {}

    if not product.get("name"):
        missing.append("product.name（你卖什么）")
    if not product.get("description") and not product.get("value_proposition"):
        missing.append("product.description 或 product.value_proposition（产品说明）")
    if not target.get("customer_profile"):
        missing.append("target.customer_profile（卖给谁）")
    if not target.get("keywords"):
        missing.append("target.keywords（客户会怎么搜索/称呼你的产品）")

    unknown_channels = [c for c in (config.get("channels") or []) if c not in C.CHANNELS]
    if unknown_channels:
        missing.append("channels 中包含未知渠道：" + ", ".join(unknown_channels))

    if missing:
        raise ConfigError("配置不完整：\n  - " + "\n  - ".join(missing))

    warnings: list[str] = []
    if not product.get("value_proposition"):
        warnings.append("建议填写 product.value_proposition，回复草稿会更具体。")
    if not target.get("pain_points"):
        warnings.append("未填写 target.pain_points，痛点类搜索词会跳过。")
    if not target.get("competitors"):
        warnings.append("未填写 target.competitors，竞品替换类搜索词会跳过。")
    if config.get("outreach", {}).get("language") not in {"auto", "zh", "en"}:
        warnings.append("outreach.language 仅支持 auto / zh / en，已回退为 auto。")
    if mode == "company" and not target.get("industry_keywords"):
        warnings.append("company 模式建议填写 target.industry_keywords，否则会用 product keywords 生成公司查询。")
    langs = target.get("languages") or []
    if any(lang not in {"zh", "en"} for lang in langs):
        warnings.append("内置查询模板目前支持中文和英文；其他语言请使用 custom_queries。")
    return warnings


def load_config(home: Path, *, required: bool = True) -> dict[str, Any]:
    path = Path(home) / "config.json"
    raw = read_json(path, None)
    if raw is None:
        if required:
            raise ConfigError(
                f"未找到配置文件 {path}。先运行 init 填入产品画像，例如：\n"
                "  demandradar init --product-name \"...\" --product-desc \"...\" "
                "--customer-profile \"...\" --keywords \"...\""
            )
        return default_config()
    if not isinstance(raw, dict):
        raise ConfigError(f"配置文件格式错误：{path} 需要是 JSON 对象。")
    return normalize_config(raw)


def save_config(home: Path, config: dict[str, Any]) -> Path:
    from .utils import atomic_write_json

    config = normalize_config(config)
    path = Path(home) / "config.json"
    already = read_json(path, None)
    config["created_at"] = (already or {}).get("created_at") or config.get("created_at") or now_iso()
    config["updated_at"] = now_iso()
    atomic_write_json(path, config)
    return path


def build_config_from_values(
    *,
    product_name: str,
    product_desc: str,
    value_prop: str = "",
    customer_profile: str = "",
    regions: Any = "",
    languages: Any = ("zh", "en"),
    keywords: Any = "",
    pain_points: Any = "",
    competitors: Any = "",
    industry_keywords: Any = "",
    exclude_keywords: Any = "",
    channels: Any = (),
    website: str = "",
    sender_name: str = "",
    sender_role: str = "",
    outreach_language: str = "auto",
) -> dict[str, Any]:
    config = default_config()
    config["product"].update(
        {
            "name": str(product_name).strip(),
            "description": str(product_desc).strip(),
            "value_proposition": str(value_prop).strip(),
            "website": str(website).strip(),
        }
    )
    target = config["target"]
    target.update(
        {
            "customer_profile": str(customer_profile).strip(),
            "regions": split_list(regions),
            "languages": normalize_languages(languages) or ["zh", "en"],
            "keywords": split_list(keywords),
            "pain_points": split_list(pain_points),
            "competitors": split_list(competitors),
            "industry_keywords": split_list(industry_keywords),
            "exclude_keywords": split_list(exclude_keywords),
        }
    )
    config["channels"] = split_list(channels)
    config["outreach"]["language"] = outreach_language or "auto"
    config["outreach"]["sender_name"] = sender_name or ""
    config["outreach"]["sender_role"] = sender_role or ""
    config["created_at"] = now_iso()
    return normalize_config(config)


def demo_config() -> dict[str, Any]:
    """A complete example profile used by the offline demo and docs."""
    config = build_config_from_values(
        product_name="AI 客服机器人",
        product_desc="面向跨境电商独立站的 AI 客服，自动回复售前售后问题，支持多语言和夜间值守。",
        value_prop="7x24 小时自动接待，减少人工客服重复回复，提升响应速度。",
        customer_profile="跨境电商独立站卖家、DTC 品牌、客服团队 1-10 人的中小团队",
        regions=["中国大陆", "东南亚"],
        languages=["zh", "en"],
        keywords=["AI 客服", "客服机器人", "客服自动化", "customer service automation", "AI customer support"],
        pain_points=["客服回复慢", "夜间没人回消息", "人工客服成本高", "多语言客服难"],
        competitors=["Zendesk", "Intercom", "Gorgias"],
        industry_keywords=["跨境电商", "独立站", "DTC", "Shopify"],
        exclude_keywords=["培训课程", "代理加盟", "招聘信息"],
        sender_name="Lin",
        sender_role="客户成功顾问",
    )
    config["created_at"] = "2026-01-01T00:00:00Z"
    return normalize_config(config)
