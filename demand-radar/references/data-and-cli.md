# 数据、评分与命令参考

## 1. 工作区文件

`--home` 指向一个工作区目录，缺省是当前目录的 `.demandradar`；`demo` 缺省是 `.demandradar-demo`。建议永远显式传同一个绝对 `--home`。

| 文件/目录 | 内容 | 谁写入 |
|---|---|---|
| `config.json` | 产品画像、目标、渠道、外联偏好、评分权重、隐私开关、查询计划配置 | `init` 或人工编辑 |
| `leads.json` | 线索库（规范化字段、评分、复核、公开联系方式、草稿、状态、备注） | `import` / `add` / `annotate` / `update` / `contact` / `enrich` / `score` / 看板 |
| `history.json` | 每条查询的文本、模式、渠道、计划次数、最近执行时间、结果记录 | `plan` / `import` / `add` / `mark-query` |
| `plan.json` | 最近一次生成的搜索计划 | `plan` |
| `exports/` | `report` / `export` / `demo` 生成的报告与表格 | 对应命令 |
| `inbox/` | 建议用来暂存宿主写入的搜索结果 JSON（工具不强制创建或读取） | Agent |

所有正式 JSON 写入使用 UTF-8、临时文件后原子替换。手工编辑前先关闭本工具的写入命令；不要同时在看板里改状态又在手工改 `leads.json`。备份工作区只需复制整个目录（注意其中含联系方式等敏感数据）。

## 2. 导入记录格式

`import --file` 支持 `.json`（数组，或含 `leads` / `results` / `items` / `data` 数组的对象）、`.jsonl` / `.ndjson`、`.csv`；`--stdin` 同样自动识别或配合 `--format json|jsonl|csv`。也可直接 `add`。CSV 表头支持中文别名（`标题/公司`、`链接`、`摘要`、`作者`、`发布时间`、`来源`、`搜索词`、`类型`、`邮箱`、`电话`、`微信`、`备注` 等）。

### 字段表

| 字段 | 必需 | 说明 / 常见别名 |
|---|---|---|
| `title` | 是 | 线索标题或公司名。别名 `name` / `company` / `company_name` / `标题` / `公司`；最多 300 字符 |
| `url` | 是 | 原帖/官网的 **http/https** 绝对链接。别名 `link` / `website` / `homepage` / `链接` / `官网`；会去 `www.`、尾部斜杠、追踪参数和片段；非法/非 http(s) 的行会报错 |
| `snippet` | 建议 | 搜索摘要或原帖节选，最多 4000 字符；别名 `description` / `summary` / `content` / `摘要` / `描述` |
| `author` | 可选 | 发帖人/联系人公开昵称，别名 `user` / `username` / `byline` / `作者` |
| `author_url` | 可选 | 作者主页链接；只保留合法 http(s) |
| `published_at` | 可选 | 发布时间，别名 `date` / `published` / `time` / `发布时间`。支持 ISO、常见中文/英文格式、Unix 秒/毫秒时间戳、相对表达（`3天前`、`2 hours ago`） |
| `source` | 可选 | 渠道 ID、名称或域名；别名 `channel` / `platform` / `site` / `来源` / `渠道`。省略时由 URL 推断，未知为 `web`；`zhihu`/`知乎`/`zhihu.com` 都规范成 `zhihu` |
| `query` | 建议 | 产生该结果的原始查询文本，去重累加用 |
| `query_id` | 建议 | `plan` 的查询 ID；有了它可准确标记历史。省略但给了 `query` 时脚本自动算；id 或文本任一匹配历史都能标完成 |
| `kind` | 可选 | `demand`（需求信号）或 `company`（目标公司）；中文 `公司/企业/account` 也会识别为 `company`。缺省 `demand` |
| `status` | 可选 | 合法状态之一，缺省 `new`；新导入的现有线索不会覆盖已有状态 |
| `notes` | 可选 | 备注；别名 `note`（`add --note`） |
| `email` / `phone` / `wechat` / `telegram` / `whatsapp` | 可选 | 你在公开页面明确看到的联系方式。可写单数（字符串）或 `emails` / `phones` 等复数列表，或嵌套 `contacts: {...}` |
| `author_url` 以外未知字段 | - | 忽略，不进入线索 |

字符串字段会去 HTML 标签/脚本/样式并压缩空白，**不会**把缺失的作者、日期、联系方式补出来。搜索工具自己返回的标题可能包含网站名后缀，导入前可人工清理；保留真实摘要比编造“更完整”的原文重要。

### 联系方式规范化

- 邮箱小写，忽略 `example.com` 等占位域名、图片文件名式假邮箱和 `yourname@` 等模板词。
- 中国大陆手机号统一为 `+86` + 11 位（无论原文写 `13800138000`、`138-0013-8000` 还是 `+86 138 0013 8000`）；大陆座机压成数字串；其他国际号码保留 `+` 和数字。
- 微信/Telegram 去掉前导 `@`；WhatsApp 链接或号码同样规范化。
- 从标题/摘要自动提取邮箱、电话默认开启；微信/TG/WhatsApp **默认不自动提取**（`privacy.allow_social: false`）。显式导入或 `contact` 手工补充始终保存。

### 去重与合并

- ID = `ld_` + 规范化 URL 的 SHA-1 前 12 位十六进制。追踪参数（`utm_*`、`gclid`、`fbclid`、`spm` 等）、`www.`、尾部斜杠、`#锚点` 不同不会产生新线索；Bing/Google 跳转链接会尝试还原真实 URL。
- 同一条再次出现时：补空字段；标题/摘要取更完整版本；作者/日期只在缺少时补，两个日期都存在取较新值；合并 `sources`、`queries`、`query_ids` 和联系方式；**保留已有 `review`、`status`、`notes`**，然后按当前配置重新评分。
- 不同 URL 的同一内容目前不会自动合并，需要语义复核判断重复并标 `reject` 或 `ignored`。
- 导入是逐行容错的：坏行进入 `error_count` / `errors`（最多显示前 30 条），好行照常入库。只有成功入库的行才自动标查询完成；全部行失败时不会把查询当已执行。

## 3. 线索状态与复核

| 状态 `status` | 面板名称 | 含义 |
|---|---|---|
| `new` | 新线索 | 刚入库，尚未处理 |
| `reviewing` | 复核中 | 正在核实/等待判断 |
| `contacted` | 已触达 | **用户实际发送后**才设置 |
| `replied` | 已回复 | 对方已实际回复 |
| `qualified` | 已确认商机 | 人工/业务确认有价值的机会 |
| `won` | 已成交 | 成交 |
| `ignored` | 已忽略 | 放弃，不再出现在待处理重点里 |

| 复核 `review.verdict` | 含义 |
|---|---|
| `unreviewed` | 尚未做语义判断（新线索默认） |
| `qualified` | 有明确需求证据，建议优先跟进 |
| `maybe` | 有痛点/相关信号但意图或匹配度不确定 |
| `reject` | 广告、招聘、教程、无关、过期或假冒需求 |

`review` 还包含 `urgency`（`unknown/low/medium/high`）、`reason`（证据）、`reply`（个性化草稿）、`reviewer`、`reviewed_at`；`annotate` 才设置这些。`status` 是另一个维度：一条 `qualified` 的线索在用户实际触达前状态仍是 `new`。默认列表/导出排除 `reject`，`--include-rejected` 或 `--verdict reject` 可查看。

## 4. 排序分怎么算

评分只用于把可能的优先线索排前面，不代替复核。分数 `0–100`，A/B 阈值默认 `≥70` / `≥45`，可在 `config.json` 的 `scoring.grade_a` / `grade_b` 调整。

### 需求信号 `demand_weights`

| 信号 | 默认满分 | 规则概览 |
|---|---|---|
| `base` | 5 | 基础分 |
| `intent` | 40 | 命中内置高意向短语（求推荐/寻找/预算/报价/外包/平替等）得 20，多命中每个 +10 封顶；弱意向短语也有少量分；中英文词表见 `scripts/demandradar/constants.py` |
| `keyword_fit` | 25 | 每个产品关键词命中 +12，每个痛点命中 +6，封顶 25 |
| `recency` | 15 | 发布时间 ≤7 天满分；≤30 天 80%；≤90 天 50%；≤180 天 20%；更早 0；未知给 25% 的安慰分 |
| `source_trust` | 10 | 渠道内置可信先验（6–9），来源越能保留买家原话越高 |
| `contact` | 5 | 有任一公开联系方式时加分 |
| 排除词惩罚 | - | 每个排除词 -15，最多 -30；且命中后总分强制不超过 `grade_b - 1`（默认 44，即 C 级） |

英文/数字关键词使用 ASCII 词边界，短词 `AI` 不会误命中 `email` 或 `training`；中文词按子串匹配。因此 `AI客服` 与 `AI 客服` 都可命中含该连续文本的句子。

### 公司 `company_weights`

| 信号 | 默认满分 | 规则概览 |
|---|---|---|
| `base` | 20 | 基础分 |
| `fit` | 30 | 填写了 `industry_keywords` 时每个命中 +15；没填时退回每个产品关键词 +8；封顶 30 |
| `region` | 10 | 文本含任一目标地区或其去“省/市”简称时满分 |
| `growth_signal` | 15 | 命中招聘、融资、扩张、出海、开店、采购、增长等信号得 8，多命中每个 +4 封顶；来源是帖子/官网简介，不等于实际采购 |
| `recency` | 10 | 与需求相同的分档 ×10/15；未知给 30% |
| `source_trust` | 10 | 同需求（渠道先验 6–9） |
| `contact` | 5 | 有公开联系方式 |
| 排除词惩罚 | - | 同需求：-15/词，封顶 -30，且总分 ≤ `grade_b - 1` |

每次 `add`/`import`/`contact`/`enrich`/`score` 会重算分数并写 `score_reasons`、`matched_keywords`、`matched_intent`。配置变化后手动 `score --home "<数据目录>" [--id ...]` 重算全部或一条。`reject` 不会自动清空分数，但报告/看板排序会把无效线索放后面或隐藏。

## 5. 命令速查

统一形式：`python "<技能目录>/scripts/demandradar.py" <命令> --home "<数据目录>" ...`。`--json` 给 Agent 解析，不带更偏人读；`--help` 查看完整参数。

| 命令 | 作用 / 关键选项 |
|---|---|
| `init` | 创建 `config.json`。必填 `--product-name --product-desc --customer-profile --keywords`；可选价值点、地区、语言、痛点、竞品、行业词、排除词、`--channels`、网站、发件人、`--outreach-language`；`--force` 覆盖配置；`--example` 写示例画像 |
| `plan` | `--mode demand|company`、`--limit N`、`--channels 知乎,reddit`、`--angles recommend,alternative`、`--exclude-done`、`--json`；保存计划并登记历史 |
| `import` | `--file PATH` 或 `--stdin`；`--format auto|json|jsonl|csv`（jsonl 需显式指定或后缀识别）；`--json` 返回新增/合并/失败/错误行/最多 50 条明细 |
| `add` | 单条：`--title --url --snippet --author --author-url --published-at --source --query --query-id --kind --note`，可重复 `--email --phone --wechat --telegram --whatsapp`；`--json` |
| `list` | 筛选 `--grade A,B`、`--status`、`--verdict`、`--kind`、`--source`、`--min-score`、`--limit`（默认 20，0=全部）、`--exclude-rejected`；按未拒绝优先、活跃优先、分数降序；`--json` |
| `show` | `--id ID [--json]`：完整线索、理由、公开联系方式、复核、建议回复/草稿 |
| `score` | 对全部或 `--id ID` 按当前配置重算；`--json` 返回各评级数量 |
| `review` | 默认取未复核且非拒绝/非成交忽略线索，按分数排序；`--limit` 默认 12，`--id` 可重复，`--include-reviewed`；`--json` 返回给 Agent 的复核包（不包含自动发送动作） |
| `annotate` | `--id --verdict qualified|maybe|reject --reason ... [--urgency high|medium|low|unknown] [--reply ...] [--reviewer ...] [--json]` |
| `draft` | `--id`（可重复）或 `--top N`（默认 10）；生成模板回复，不发送；`--json` |
| `enrich` | `--id`（可重复）或默认按分数选目标；`--limit` 默认 3；`--force` 忽略已有联系方式/7 天内尝试；抓取公网页面提取可见商务联系方式 |
| `contact` | `--id` + 至少一项 `--email/--phone/--wechat/--telegram/--whatsapp`（可重复），补充你核实的公开联系方式 |
| `update` | `--id` + `--status`（合法状态）和/或 `--note` 全量替换和/或 `--append-note` 追加；`--json` |
| `stats` | 汇总总数、评级、状态、复核、各来源、联系方式数、近 7 天新增、查询计划/执行数 |
| `mark-query` | `--query-id ID` 或 `--query "原文"`；`--results N`；把查询标为已执行（含 0 结果） |
| `export` | `--format csv|json|xlsx`；`--output` 默认 `<数据目录>/exports/demand-radar-时间戳.格式`；筛选同 `list`，默认排除 `reject`，`--include-rejected` 包含 |
| `report` | `--format both|md|html`；`--limit` 优先跟进条数默认 20；筛选同上；写入带时间戳文件及 `latest.md` / `latest.html` |
| `serve` | `--host` 默认 `127.0.0.1`、`--port` 默认 8765、`--open`；启动本地可写看板 |
| `demo` | `--force`；写入合成配置/14 条合成线索（含抖音、快手）及看板、Markdown、CSV，完全离线，不代表真实客户 |

退出码：`0` 成功；`2` 参数/配置/业务错误（stderr 有中文说明）；`130` 用户中断。`import` 部分行失败仍返回 0，要检查 `error_count`。`plan` 没有候选会报错；已执行的查询被 `--exclude-done` 排空时返回成功且 `queries: []`。

## 6. 报告与看板

- **Markdown**：画像摘要、评级/联系方式/查询统计、按分数排序的优先跟进、评分依据、公开联系方式、语义复核与理由、建议回复。适合直接贴给用户或归档。
- **静态 HTML**：单文件、可离线打开。顶部“已启用渠道”展示当前画像/语言/模式允许的全部渠道及各自线索数（0 条也显示），点击渠道可按来源筛选；来源下拉框同样列出全部已启用渠道，而不只列已有线索的站点。可按搜索词/评级/复核/跟进状态/来源/排序筛选，30 条加载更多，复制回复，导出当前筛选 CSV。`status`/`notes` 等改动只在当前页面会话有效，刷新丢失。
- **`serve` 可写看板**：同上的界面加“刷新数据”；改跟进状态会 `POST /api/update` 原子写回 `leads.json`；笔记当前无界面编辑入口，用 `update --note/--append-note`。接口：`GET /health`、`GET /api/leads`、`GET /api/stats`、`GET /`；`POST /api/update` 仅接受本机同源 `application/json`、正文 ≤1MB，仅 `status`/`notes` 可改。无登录鉴权，**只应绑定 127.0.0.1**；不要把端口暴露到公网或不可信局域网。
- **CSV**：UTF-8 带 BOM，Excel 直接打开；31 列（标题、链接、来源、作者/日期、分数/评级、状态、复核、建议回复、各类联系方式、关键词/理由、摘要、搜索词、备注、时间等）。文本列以 `= + - @` 开头会加 `'`，防止公式注入；`url` 保留原链接。
- **XLSX**：真正的 Office Open XML 工作簿，冻结首行、表头样式、自动筛选、列宽；纯标准库生成，**不需要 openpyxl/pip 安装**；单元格全部为内联文本，不写可执行公式。支持最多 1,048,575 条数据行/表，超限会报错提示先筛选。
- **JSON**：当前筛选列表的公开字段（`lead_public_dict`），适合再加工。

`report` / `export` 的筛选参数：`--grade --status --verdict --kind --source --min-score`；`export` 额外支持 `--format json`，`report` 用 `--format both|md|html`。

## 7. 常见直接修改配置

```json
{
  "privacy": {
    "respect_robots": true,
    "extract_contacts": true,
    "allow_phone": true,
    "allow_social": false,
    "allow_private_hosts": false
  },
  "outreach": {"language": "auto", "max_chars": 220, "sender_name": "Lin", "sender_role": "客户成功顾问"},
  "query_plan": {"default_limit": 24, "max_limit": 200},
  "scoring": {"grade_a": 70, "grade_b": 45}
}
```

- `outreach.language`：`auto` 跟随线索语言、`zh` 强制中文、`en` 强制英文；`max_chars` 限制模板长度（80–2000）。
- `privacy.allow_social`：仅当用户同意收集公开社交账号时设 `true`。
- `privacy.allow_private_hosts`：**仅供你在本地测试假数据时临时开启**。处理任何不可信搜索结果时必须保持 `false`（默认）。
- 未知渠道/缺少必填画像会让下一条需要配置的命令报错；直接编辑产生语法错误时读取配置也会报错，先恢复有效 JSON。
