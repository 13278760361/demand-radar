"""Static definitions for Demand Radar.

The channel definitions drive both the all-web query planner and the source
labels used by reports.  They intentionally contain no network logic.
"""
from __future__ import annotations

VERSION = "1.1.0"

# ---------------------------------------------------------------------------
# Pipeline vocabulary
# ---------------------------------------------------------------------------
STATUSES = [
    "new",        # 刚入库
    "reviewing",  # 待人工/Agent 复核
    "contacted",  # 已首次触达
    "replied",    # 对方已回复
    "qualified",  # 确认是有效商机
    "won",        # 已成交
    "ignored",    # 放弃
]

STATUS_LABELS = {
    "new": "新线索",
    "reviewing": "复核中",
    "contacted": "已触达",
    "replied": "已回复",
    "qualified": "已确认商机",
    "won": "已成交",
    "ignored": "已忽略",
}

VERDICTS = ["unreviewed", "qualified", "maybe", "reject"]
VERDICT_LABELS = {
    "unreviewed": "待复核",
    "qualified": "确认有效",
    "maybe": "可能有效",
    "reject": "无效",
}
URGENCY_LEVELS = ["unknown", "low", "medium", "high"]
URGENCY_LABELS = {
    "unknown": "未知",
    "low": "低",
    "medium": "中",
    "high": "高",
}
KINDS = ["demand", "company"]
MODE_LABELS = {"demand": "需求信号", "company": "目标公司"}

# ---------------------------------------------------------------------------
# Channels
# ---------------------------------------------------------------------------
# weight: query-planning priority (higher means show this channel earlier)
# trust:  lead scoring prior (0-10), reflecting how directly the channel
#         exposes a real buyer's own words
# languages / modes: which query languages and lead modes may use the channel
CHANNELS = {
    "web": {
        "label": "全网搜索",
        "short": "全网",
        "site_terms": [],
        "languages": ["zh", "en"],
        "modes": ["demand", "company"],
        "kind": "web",
        "weight": 0.78,
        "trust": 7,
    },
    "zhihu": {
        "label": "知乎",
        "short": "知乎",
        "site_terms": ["zhihu.com"],
        "languages": ["zh"],
        "modes": ["demand"],
        "kind": "qa",
        "weight": 0.95,
        "trust": 9,
    },
    "xiaohongshu": {
        "label": "小红书",
        "short": "小红书",
        "site_terms": ["xiaohongshu.com"],
        "languages": ["zh"],
        "modes": ["demand"],
        "kind": "social",
        "weight": 0.92,
        "trust": 8,
    },
    "douyin": {
        "label": "抖音",
        "short": "抖音",
        "site_terms": ["douyin.com"],
        "languages": ["zh"],
        "modes": ["demand"],
        "kind": "social",
        "weight": 0.76,
        "trust": 7,
    },
    "kuaishou": {
        "label": "快手",
        "short": "快手",
        "site_terms": ["kuaishou.com", "gifshow.com"],
        "languages": ["zh"],
        "modes": ["demand"],
        "kind": "social",
        "weight": 0.74,
        "trust": 7,
    },
    "weibo": {
        "label": "微博",
        "short": "微博",
        "site_terms": ["weibo.com"],
        "languages": ["zh"],
        "modes": ["demand"],
        "kind": "social",
        "weight": 0.78,
        "trust": 7,
    },
    "tieba": {
        "label": "百度贴吧",
        "short": "贴吧",
        "site_terms": ["tieba.baidu.com"],
        "languages": ["zh"],
        "modes": ["demand"],
        "kind": "community",
        "weight": 0.76,
        "trust": 7,
    },
    "v2ex": {
        "label": "V2EX",
        "short": "V2EX",
        "site_terms": ["v2ex.com"],
        "languages": ["zh"],
        "modes": ["demand"],
        "kind": "community",
        "weight": 0.86,
        "trust": 8,
    },
    "xianyu": {
        "label": "闲鱼",
        "short": "闲鱼",
        "site_terms": ["goofish.com", "xianyu.com"],
        "languages": ["zh"],
        "modes": ["demand"],
        "kind": "marketplace",
        "weight": 0.86,
        "trust": 7,
    },
    "zbj": {
        "label": "猪八戒等服务外包平台",
        "short": "外包平台",
        "site_terms": ["zbj.com"],
        "languages": ["zh"],
        "modes": ["demand"],
        "kind": "outsourcing",
        "weight": 0.94,
        "trust": 8,
    },
    "procurement": {
        "label": "政府采购/招标",
        "short": "招标采购",
        "site_terms": ["ccgp.gov.cn", "chinabidding.cn"],
        "languages": ["zh"],
        "modes": ["demand"],
        "kind": "procurement",
        "weight": 0.96,
        "trust": 9,
    },
    "wechat_articles": {
        "label": "微信公众号文章",
        "short": "公众号",
        "site_terms": ["mp.weixin.qq.com"],
        "languages": ["zh"],
        "modes": ["demand"],
        "kind": "content",
        "weight": 0.60,
        "trust": 7,
    },
    "reddit": {
        "label": "Reddit",
        "short": "Reddit",
        "site_terms": ["reddit.com"],
        "languages": ["en"],
        "modes": ["demand"],
        "kind": "community",
        "weight": 0.95,
        "trust": 9,
    },
    "x": {
        "label": "X (Twitter)",
        "short": "X",
        "site_terms": ["x.com", "twitter.com"],
        "languages": ["en"],
        "modes": ["demand"],
        "kind": "social",
        "weight": 0.88,
        "trust": 8,
    },
    "linkedin": {
        "label": "LinkedIn",
        "short": "LinkedIn",
        "site_terms": ["linkedin.com"],
        "languages": ["zh", "en"],
        "modes": ["demand", "company"],
        "kind": "social",
        "weight": 0.90,
        "trust": 8,
    },
    "quora": {
        "label": "Quora",
        "short": "Quora",
        "site_terms": ["quora.com"],
        "languages": ["en"],
        "modes": ["demand"],
        "kind": "qa",
        "weight": 0.82,
        "trust": 8,
    },
    "upwork": {
        "label": "Upwork 等自由职业平台",
        "short": "Upwork",
        "site_terms": ["upwork.com"],
        "languages": ["en"],
        "modes": ["demand"],
        "kind": "outsourcing",
        "weight": 0.96,
        "trust": 9,
    },
    "indiehackers": {
        "label": "Indie Hackers",
        "short": "IndieHackers",
        "site_terms": ["indiehackers.com"],
        "languages": ["en"],
        "modes": ["demand"],
        "kind": "community",
        "weight": 0.88,
        "trust": 8,
    },
    "hackernews": {
        "label": "Hacker News",
        "short": "Hacker News",
        "site_terms": ["news.ycombinator.com"],
        "languages": ["en"],
        "modes": ["demand"],
        "kind": "community",
        "weight": 0.86,
        "trust": 8,
    },
    "producthunt": {
        "label": "Product Hunt",
        "short": "Product Hunt",
        "site_terms": ["producthunt.com"],
        "languages": ["en"],
        "modes": ["demand"],
        "kind": "community",
        "weight": 0.74,
        "trust": 7,
    },
    "facebook": {
        "label": "Facebook 群组/主页",
        "short": "Facebook",
        "site_terms": ["facebook.com"],
        "languages": ["en"],
        "modes": ["demand"],
        "kind": "social",
        "weight": 0.74,
        "trust": 7,
    },
    "youtube": {
        "label": "YouTube",
        "short": "YouTube",
        "site_terms": ["youtube.com"],
        "languages": ["zh", "en"],
        "modes": ["demand"],
        "kind": "social",
        "weight": 0.60,
        "trust": 6,
    },
    "cn_directories": {
        "label": "中国企业名录/工商信息",
        "short": "企业名录",
        "site_terms": ["qcc.com", "tianyancha.com", "aiqicha.baidu.com"],
        "languages": ["zh"],
        "modes": ["company"],
        "kind": "directory",
        "weight": 0.82,
        "trust": 6,
    },
    "global_directories": {
        "label": "海外企业名录/点评站",
        "short": "海外名录",
        "site_terms": ["crunchbase.com", "yelp.com", "yellowpages.com"],
        "languages": ["en"],
        "modes": ["company"],
        "kind": "directory",
        "weight": 0.82,
        "trust": 6,
    },
    "crunchbase": {
        "label": "Crunchbase",
        "short": "Crunchbase",
        "site_terms": ["crunchbase.com"],
        "languages": ["en"],
        "modes": ["company"],
        "kind": "directory",
        "weight": 0.80,
        "trust": 6,
    },
    "yelp": {
        "label": "Yelp",
        "short": "Yelp",
        "site_terms": ["yelp.com"],
        "languages": ["en"],
        "modes": ["company"],
        "kind": "directory",
        "weight": 0.72,
        "trust": 6,
    },
}

# Source text found in imported results -> canonical channel id
SOURCE_ALIASES = {
    "知乎": "zhihu",
    "zhihu.com": "zhihu",
    "小红书": "xiaohongshu",
    "xhs": "xiaohongshu",
    "xiaohongshu.com": "xiaohongshu",
    "抖音": "douyin",
    "douyin.com": "douyin",
    "快手": "kuaishou",
    "kuaishou.com": "kuaishou",
    "gifshow.com": "kuaishou",
    "微博": "weibo",
    "weibo.com": "weibo",
    "贴吧": "tieba",
    "百度贴吧": "tieba",
    "v2ex.com": "v2ex",
    "闲鱼": "xianyu",
    "goofish.com": "xianyu",
    "猪八戒": "zbj",
    "zbj.com": "zbj",
    "招标": "procurement",
    "政采": "procurement",
    "公众号": "wechat_articles",
    "mp.weixin.qq.com": "wechat_articles",
    "twitter": "x",
    "x.com": "x",
    "twitter.com": "x",
    "linkedin.com": "linkedin",
    "upwork.com": "upwork",
    "indiehackers.com": "indiehackers",
    "news.ycombinator.com": "hackernews",
    "hn": "hackernews",
    "producthunt.com": "producthunt",
    "facebook.com": "facebook",
    "youtube.com": "youtube",
    "企查查": "cn_directories",
    "天眼查": "cn_directories",
    "qcc.com": "cn_directories",
    "tianyancha.com": "cn_directories",
    "crunchbase.com": "crunchbase",
    "yelp.com": "yelp",
    "google": "web",
    "bing": "web",
    "baidu": "web",
    "搜索": "web",
    "搜索引擎": "web",
    "全网": "web",
    "web": "web",
}

DOMAIN_TO_CHANNEL = {
    "zhihu.com": "zhihu",
    "xiaohongshu.com": "xiaohongshu",
    "xhslink.com": "xiaohongshu",
    "douyin.com": "douyin",
    "iesdouyin.com": "douyin",
    "kuaishou.com": "kuaishou",
    "gifshow.com": "kuaishou",
    "weibo.com": "weibo",
    "weibo.cn": "weibo",
    "tieba.baidu.com": "tieba",
    "v2ex.com": "v2ex",
    "goofish.com": "xianyu",
    "xianyu.com": "xianyu",
    "zbj.com": "zbj",
    "ccgp.gov.cn": "procurement",
    "chinabidding.cn": "procurement",
    "mp.weixin.qq.com": "wechat_articles",
    "reddit.com": "reddit",
    "x.com": "x",
    "twitter.com": "x",
    "linkedin.com": "linkedin",
    "quora.com": "quora",
    "upwork.com": "upwork",
    "indiehackers.com": "indiehackers",
    "news.ycombinator.com": "hackernews",
    "producthunt.com": "producthunt",
    "facebook.com": "facebook",
    "youtube.com": "youtube",
    "youtu.be": "youtube",
    "qcc.com": "cn_directories",
    "tianyancha.com": "cn_directories",
    "aiqicha.baidu.com": "cn_directories",
    "crunchbase.com": "crunchbase",
    "yelp.com": "yelp",
}

# ---------------------------------------------------------------------------
# Demand angles
# ---------------------------------------------------------------------------
DEMAND_ANGLES = [
    {
        "id": "recommend",
        "label": "求推荐",
        "weight": 0.98,
        "term": "keywords",
        "templates": {
            "zh": ["求推荐 {term}", "有没有好用的 {term}", "{term} 哪家好", "有人用过 {term} 吗"],
            "en": ["looking for {term} recommendation", "best {term} for", "anyone using {term}", "recommend a {term}"],
        },
    },
    {
        "id": "problem",
        "label": "痛点求助",
        "weight": 0.94,
        "term": "pain_points",
        "templates": {
            "zh": ["{term} 怎么解决", "有没有工具能解决 {term}", "{term} 求支招"],
            "en": ["how to solve {term}", "tool for {term}", "struggling with {term}"],
        },
    },
    {
        "id": "alternative",
        "label": "替换竞品",
        "weight": 0.97,
        "term": "competitors",
        "templates": {
            "zh": ["{term} 替代", "{term} 平替", "{term} 太贵 想换", "从 {term} 换到"],
            "en": ["{term} alternative", "{term} replacement", "switching from {term}"],
        },
    },
    {
        "id": "price",
        "label": "询价采购",
        "weight": 0.92,
        "term": "keywords",
        "templates": {
            "zh": ["{term} 多少钱", "{term} 报价", "{term} 采购"],
            "en": ["{term} pricing", "buy {term}", "{term} quote"],
        },
    },
    {
        "id": "outsource",
        "label": "外包找人",
        "weight": 0.96,
        "term": "keywords",
        "templates": {
            "zh": ["{term} 外包", "找人做 {term}", "谁能做 {term}", "接单 {term}"],
            "en": ["outsource {term}", "hire {term} freelancer", "need someone to {term}"],
        },
    },
    {
        "id": "urgent",
        "label": "紧急需求",
        "weight": 0.90,
        "term": "keywords",
        "templates": {
            "zh": ["急 {term}", "{term} 急单", "{term} 本周要"],
            "en": ["{term} asap", "urgent {term}", "need {term} fast"],
        },
    },
    {
        "id": "local",
        "label": "本地需求",
        "weight": 0.84,
        "term": "keywords",
        "requires_region": True,
        "templates": {
            "zh": ["{region} {term} 推荐", "{region} {term} 哪家好"],
            "en": ["{term} in {region}", "{term} services in {region}"],
        },
    },
]

# ---------------------------------------------------------------------------
# Company / outbound angles
# ---------------------------------------------------------------------------
COMPANY_ANGLES = [
    {
        "id": "directory",
        "label": "企业名录",
        "weight": 0.95,
        "term": "industry_keywords",
        "templates": {
            "zh": [
                "{region} {term} 公司 名单",
                "{region} {term} 企业",
                "{term} 公司 官网",
                "{region} {term} 供应商",
            ],
            "en": [
                "{term} companies in {region}",
                "top {term} companies {region}",
                "{term} companies list",
                "{term} suppliers in {region}",
            ],
        },
    },
    {
        "id": "growth",
        "label": "扩张/采购信号",
        "weight": 0.98,
        "term": "industry_keywords",
        "templates": {
            "zh": [
                "{region} {term} 公司 招聘",
                "{region} {term} 企业 融资",
                "{term} 公司 出海",
                "{term} 企业 扩张",
            ],
            "en": [
                "{term} companies hiring {region}",
                "{term} startup funding",
                "{term} companies expanding",
                "{term} business expansion",
            ],
        },
    },
    {
        "id": "local",
        "label": "本地商家",
        "weight": 0.78,
        "term": "industry_keywords",
        "requires_region": True,
        "templates": {
            "zh": ["{region} {term} 商家", "{region} {term} 门店"],
            "en": ["{term} businesses in {region}", "{term} services near {region}"],
        },
    },
]

# Intent cues used by the deterministic scorer.  The host agent still makes
# the semantic judgement; these cues are a prioritisation aid, not a verdict.
DEMAND_INTENT_TERMS = {
    "zh": [
        "求推荐", "有没有推荐", "推荐一下", "谁用过", "用过", "想找", "正在找",
        "寻找", "求介绍", "求购", "需要", "采购", "招标", "外包", "谁能做",
        "有没有人", "接单", "报价", "预算", "多少钱", "哪家好", "怎么选",
        "替代", "平替", "急", "求支招", "怎么解决", "想换", "换掉",
    ],
    "en": [
        "looking for", "need a", "need an", "seeking", "recommend", "recommendation",
        "anyone using", "alternative", "alternatives", "replacement", "switching from",
        "switch from", "hire", "hiring", "outsource", "quote", "pricing", "budget",
        "asap", "urgent", "can anyone", "where can i find", "best tool", "suggestions",
        "help me find", "how to solve", "frustrated with",
    ],
}

WEAK_INTENT_TERMS = {
    "zh": ["怎么", "如何", "好用", "推荐", "对比", "比较", "选型", "工具", "软件", "服务", "方案"],
    "en": ["how to", "best", "vs", "comparison", "which", "suggestions", "help", "tool", "software", "service"],
}

GROWTH_SIGNAL_TERMS = {
    "zh": ["招聘", "融资", "扩张", "出海", "新业务", "开店", "采购", "采购负责人", "增长"],
    "en": ["hiring", "funding", "raised", "expansion", "expanding", "new market", "procurement", "growth", "launch"],
}

# ---------------------------------------------------------------------------
# Default scoring and outreach settings
# ---------------------------------------------------------------------------
DEFAULT_SCORING = {
    "grade_a": 70,
    "grade_b": 45,
    "demand_weights": {
        "base": 5,
        "intent": 40,
        "keyword_fit": 25,
        "recency": 15,
        "source_trust": 10,
        "contact": 5,
    },
    "company_weights": {
        "base": 20,
        "fit": 30,
        "region": 10,
        "growth_signal": 15,
        "recency": 10,
        "source_trust": 10,
        "contact": 5,
    },
}

DEFAULT_OUTREACH = {
    "language": "auto",          # auto | zh | en
    "max_chars": 220,
    "sender_name": "",
    "sender_role": "",
    "tone": "真诚、具体、不过度推销",
}

DEFAULT_PRIVACY = {
    "evidence_only": True,
    "respect_robots": True,
    "extract_contacts": True,
    "allow_phone": True,
    "allow_social": False,
    # Never let an imported lead turn the local enrichment fetcher into an
    # SSRF probe of loopback, LAN or cloud-metadata addresses.
    "allow_private_hosts": False,
}

DEFAULT_QUERY_PLAN = {
    "default_limit": 24,
    "max_limit": 200,
}

# Channels that tend to be less useful for certain buyer intents are left in
# the pool; the diversity penalty in the planner prevents any single channel
# from monopolising a plan.

DEFAULT_LANGUAGES = ["zh", "en"]
