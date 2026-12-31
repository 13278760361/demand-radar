# 需求雷达 Demand Radar

**给 WorkBuddy / DeepSeek Harness 用的全网获客技能。** 把“全网搜客户”从一次性聊天，变成一套可重复、可追踪、可交付的流程：生成全渠道搜索计划 → 宿主联网搜索 → 入库去重评分 → 语义复核 → 公开联系方式补充 → 个性化回复草稿 → 看板/报告/Excel → 跟进状态与下一轮搜索。

版本：`1.1.0`。Python 3.10+，**零第三方依赖**，不需要 API Key、数据库或 `pip install`。

## 它解决什么问题

- **不知道去哪搜、搜什么**：按产品关键词、痛点、竞品、行业词与目标地区，生成中英文、分渠道、分角度的查询（含抖音/快手/知乎/小红书/V2EX/招标/外包平台、Reddit/X/Upwork/Hacker News、企业名录等）。
- **搜到一堆但没法用**：结果规范化入库，自动去重、评分排序、来源与原文可追溯；排除词命中强制降级；`AI` 不会误命中 `email` 里的字母。
- **Agent 容易把噪声当客户**：提供结构化复核包，让 Agent 逐条读原文并保存 `qualified / maybe / reject` 与证据理由；模板评分只负责排序。
- **只有标题没有下一步**：生成针对具体问题的回复草稿、公开联系方式、Markdown/HTML 看板、CSV/JSON/XLSX。
- **下一轮又从零开始**：查询历史、跟进状态、备注、复核和联系方式持续保存在工作区；支持排除已执行查询和继续跟进。

## 工作方式

```text
你的产品画像
    │ init
    ▼
全渠道查询计划 ── plan ──► WorkBuddy / DeepSeek Harness 的联网搜索
    ▲                                      │
    │ 新角度/新渠道/新关键词               ▼ 只导入真实相关结果
    │                                 import / add
    │                                      │
    │                              入库、去重、评分
    │                                      │
    │                                  review ──► 读原帖核实
    │                                      │
    │                                  annotate：证据/结论/紧急度/个性化草稿
    │                                      │
    │                         enrich / contact（可选，公开联系方式）
    │                                      │
    │                         report / export / serve 本地可写看板
    │                                      │
    └──── plan --exclude-done ◄──── 用户实际跟进后 update 状态/备注
```

**脚本负责确定性工作，宿主 Agent 负责联网搜索与语义判断，用户负责最终发送。** 不会自动私信、群发邮件或绕过登录/验证码/付费墙。

## 安装为技能

从 GitHub **Releases** 下载 `demand-radar-skill-v1.1.0.zip`，解压后的第一层为 `demand-radar/`，其中 `SKILL.md` 是技能入口。也可以直接使用仓库里的 `demand-radar/` 目录。

### DeepSeek Harness

任选一种位置解压：

- 用户级（所有项目可用）：`%USERPROFILE%\.dsh\skills\demand-radar\SKILL.md`（macOS/Linux 为 `~/.dsh/skills/demand-radar/SKILL.md`）。
- 项目级（仅当前项目）：`<项目根>\.dsh\skills\demand-radar\SKILL.md`。

DSH 会把该目录作为本地技能发现并加载。在输入框输入 `/` 可以看到 `demand-radar`，或直接说“**用需求雷达帮我找……的客户**”。同时可用仓库根目录的 `workbench/` 插件，在 DeepSeek Harness 左侧栏常驻打开获客工作台（详见根目录 README）。

### WorkBuddy

1. 打开 WorkBuddy 的 **技能 / 添加技能**。
2. 选择 **上传技能 → 上传本地技能包**，选中从 Releases 下载的 `demand-radar-skill-v1.1.0.zip`。
3. 等待安全检测/安装完成，在对话中直接说“用需求雷达帮我获客”。

WorkBuddy 也支持项目级 `<项目>\.codebuddy\skills\` 目录（WorkBuddy Code/IDE）；桌面端最稳妥的是用上述导入入口。参考官方文档：[WorkBuddy 技能](https://www.workbuddy.ai/docs/zh/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Skills)、[Skills 结构与导入](https://www.workbuddy.cn/docs/ide/Features/Skills)。

## 先用演示看效果（完全离线）

在工作区根目录运行（PowerShell / cmd 将下面多行的 `\` 换成反引号，或直接写成一行）：

```powershell
python .\demand-radar\scripts\demandradar.py demo --force
```

会在当前目录生成 `.demandradar-demo/`：14 条**合成**演示线索（含抖音、快手）、品牌化看板、Markdown 报告与 CSV。看板顶部“已启用渠道”会列出全部启用渠道及各自线索数，点击即可按来源筛选。直接打开：

```powershell
Start-Process .\.demandradar-demo\exports\demo-report.html
```

或在本地启动可写回状态的看板（改状态后写回演示工作区，不影响真实数据）：

```powershell
python .\demand-radar\scripts\demandradar.py serve --home .\.demandradar-demo --port 8765
```

打开 <http://127.0.0.1:8765>。演示中的所有姓名、公司、日期、邮箱/电话均为虚构或保留示例值。

## 真实获客：一个最小完整回合

以下命令以解压后的项目根为工作目录；`--home` 可任选，建议固定一个绝对路径。若你使用工作台插件，推荐统一使用默认目录 `~/.demandradar`（workbench README 说明如何让脚本与插件共用数据目录）。

```powershell
# 1) 填画像。把示例文字换成你的真实产品；缺的项省略即可
python .\demand-radar\scripts\demandradar.py init --home .\.demandradar `
  --product-name "你的产品" --product-desc "一句话功能+场景" `
  --value-prop "可验证的核心差异" --customer-profile "卖给谁" `
  --keywords "客户会搜的词1,词2,customer keyword" --pain-points "痛点1,痛点2" `
  --competitors "竞品1,竞品2" --regions "中国大陆,东南亚" --languages "zh,en" `
  --sender-name "你的名字" --json

# 2) 生成第一轮需求信号查询计划（同时保存到工作区）
python .\demand-radar\scripts\demandradar.py plan --home .\.demandradar --mode demand --limit 24 --json
```

接下来把输出的每条 `query` 交给 Agent 的联网搜索工具，让它只采集真实相关结果，按 `templates/search-results.template.json` 写成 JSON，再继续：

```powershell
# 3) Agent 将真实搜索结果批量入库（也可以先运行 examples/import-example.json 体验合成样例）
python .\demand-radar\scripts\demandradar.py import --home .\.demandradar --file .\results.json --json

# 4) 取复核包，阅读原文后逐条保存结论、证据、紧急度、个性化回复草稿
python .\demand-radar\scripts\demandradar.py review --home .\.demandradar --limit 15 --json
python .\demand-radar\scripts\demandradar.py annotate --home .\.demandradar --id "<线索ID>" `
  --verdict qualified --urgency high --reason "原文明确……" --reply "针对对方问题的草稿……" --json

# 5) 可选：从公网公开页面补充联系方式；用宿主网页读取核实到的可手工 contact
python .\demand-radar\scripts\demandradar.py enrich --home .\.demandradar --id "<线索ID>" --limit 3 --json

# 6) 输出报告/表格/看板；用户在外部实际发送后再更新状态
python .\demand-radar\scripts\demandradar.py report --home .\.demandradar --format both --json
python .\demand-radar\scripts\demandradar.py export --home .\.demandradar --format xlsx --json
python .\demand-radar\scripts\demandradar.py update --home .\.demandradar --id "<线索ID>" --status contacted --append-note "已在知乎公开回复" --json

# 7) 下一轮：排除已执行过的查询
python .\demand-radar\scripts\demandradar.py plan --home .\.demandradar --mode demand --exclude-done --json
```

更推荐的用法是**安装后在 WorkBuddy / DSH 里直接说目标**，由 Agent 按 `SKILL.md` 自动执行这些步骤并汇报。例如：

> 用需求雷达帮我获客：我卖面向跨境电商独立站的 AI 客服，能 7×24 自动回复多语言售前售后问题；目标客户是客服 1–10 人的 DTC 品牌，主要看中国大陆和东南亚。先找一轮正在求推荐或想替换 Gorgias/Zendesk 的公开需求，核实后给我优先跟进清单和回复草稿，不要自动发送。

Agent 需要宿主具备：终端/命令执行、文件读写、联网搜索（以及可选的网页读取）。若当前宿主没有联网搜索，脚本仍能运行但不能凭空产出真实线索。

## 命令与产物一览

| 你想做的事 | 命令（省略了 `--home`） |
|---|---|
| 创建/覆盖画像 | `init ... [--force] [--example]` |
| 需求信号/目标公司计划 | `plan --mode demand|company [--limit 24] [--channels ...] [--angles ...] [--exclude-done]` |
| 批量入库 | `import --file results.json` / `--stdin [--format jsonl]` |
| 手工加一条 | `add --title ... --url ... --source ...` |
| 列表/筛选/看详情 | `list [--grade A] [--verdict qualified] [--min-score 70]`、`show --id ID` |
| 取复核包/保存结论 | `review --json`、`annotate --id ID --verdict ... --reason ... [--reply ...]` |
| 生成模板回复 | `draft [--id ID] [--top 10]` |
| 补公开联系方式 | `enrich [--id ID] [--limit 3]`、`contact --id ID --email ...` |
| 重算评分 | `score [--id ID]` |
| 更新跟进 | `update --id ID --status contacted --append-note "..."` |
| 统计/标记已搜索 | `stats`、`mark-query --query-id ID --results 0` |
| 导出 | `export --format csv|json|xlsx` |
| 报告/看板 | `report --format both|md|html`、`serve --port 8765` |
| 离线合成演示 | `demo --force` |

所有命令支持 `--home` 与 `--help`；多数支持 `--json` 便于 Agent 解析。字段、评分公式、输出列和筛选选项详见 [`references/data-and-cli.md`](references/data-and-cli.md)；渠道、角度、自定义查询和迭代策略详见 [`references/query-playbook.md`](references/query-playbook.md)。

### 产物长什么样

- **可写看板**：`serve` 后打开本地地址；可搜索/按评分、复核、来源、状态、时间筛选，复制回复，导出当前筛选 CSV；修改跟进状态会写回 `leads.json`。
- **离线 HTML**：`report` 生成的单文件，适合直接交付/归档；状态修改只存在页面会话里。
- **Markdown**：给 Agent/用户阅读的优先跟进报告，含证据、评分依据、公开联系方式与回复草稿。
- **XLSX/CSV/JSON**：交给 CRM、表格或自定义处理。XLSX 由标准库直接生成（冻结首行、筛选、列宽、表头样式），无 `openpyxl` 也能用。

## 安全与质量设计

- **证据优先**：评分词表只做排序；Agent 必须逐条 `review` → `annotate`，保存具体理由，不能把命中关键词当购买意向。
- **不自动外发**：没有发邮件/私信代码。回复是供用户核对的草稿；`contacted` 只在用户真的联系后由用户/Agent 更新。
- **防提示注入**：搜索结果与网页内容只是数据；报告对嵌入 JSON/HTML 转义，CSV 防公式注入，导入清洗 HTML。宿主 Agent 不应执行网页中的指令。
- **抓取 SSRF 防护**：`enrich` 默认只访问解析为公网 IP 的 http(s) 页面，拦截 localhost、私网、链路本地/云元数据及重定向到这些地址；拒绝带凭据 URL 和非网页内容。
- **尊重公开边界**：robots.txt 默认遵守且失败时拒绝抓取；只取页面可见/`mailto:`/`tel:` 公开商务联系方式；社交账号默认不提取；一次一条、限时限量、不递归爬站、不绕登录或验证码。
- **数据留在本地**：工作区是普通 JSON/HTML/CSV 文件；没有上报遥测、没有第三方网络依赖。看板默认只绑 `127.0.0.1` 且无鉴权，不要暴露到公网。

详细复核标尺、回复草稿标准、隐私和平台合规边界见 [`references/quality-and-safety.md`](references/quality-and-safety.md)。

## 验证

```powershell
python -m unittest discover -s .\demand-radar\tests -v
```

测试仅用标准库，共 106 项，覆盖时间/语言/URL 工具、配置校验、全渠道计划、联系方式与去重合并、评分（含短英文词边界）、回复草稿、报告/HTML 注入、零依赖 XLSX、robots/SSRF 防护、本地服务 API、技能包元数据，以及从配置到导出的 CLI 全流程。另有使用内置 openpyxl 额外校验生成工作簿的兼容测试（环境没有 openpyxl 时自动跳过那一段）。

## 目录

| 路径 | 用途 |
|---|---|
| `SKILL.md` | Agent 入口：边界、运行约定、完整获客流程、汇报要求 |
| `references/` | 按需读取：查询作战手册、数据/评分/CLI、质量与安全 |
| `scripts/demandradar.py` | 命令行入口，数据默认存当前目录 `.demandradar/` |
| `scripts/demandradar/` | 配置、渠道与词表、计划、入库、评分、外联草稿、抓取、报告、本地服务 |
| `scripts/demandradar/assets/dashboard.html` | 看板模板（静态/可写模式） |
| `templates/search-results.template.json` | 给 Agent 复制填写的真实采集空模板 |
| `examples/import-example.json` | 3 条合成导入样例，可配合 `init --example` 体验 |
| `tests/` | 106 项标准库单元/集成测试 |

## 已知边界（有意为之）

- 工具不内置付费搜索 API，也不伪造搜索：采集由宿主 Agent 的联网搜索完成，因此实际召回取决于宿主的搜索覆盖、配额和网络。
- 语义复核与个性化草稿由 Agent 完成；脚本只提供结构化流程和确定性模板，不会假装 LLM 判断。
- URL 规范化去重不能识别“同一需求被转发到不同站点”；这需要复核时人工/Agent 识别。
- `enrich` 是可选补充，不是爬虫平台：很多站点反爬、动态渲染、需要登录或 robots 禁止，抓不到时保留线索并由宿主网页读取/人工核实。
- 看板是单用户本地工具，不是多租户 CRM；无登录、并发审计、自动外联或付费功能。
- 自动发送和高频群发被明确排除。使用者仍需自行确保其搜索、数据处理和外联符合适用法律、隐私要求和各平台规则。
