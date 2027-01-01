# 需求雷达 · Demand Radar

**给 WorkBuddy / DeepSeek Harness 用的全网获客技能，以及一个常驻在 DeepSeek Harness 左侧栏的获客工作台。**

把公开的求推荐、换竞品、问报价、找人做等需求信号，整理成可复核、可跟进、可交付的客户线索——不用部署服务器，线索和跟进记录都在你本机的 `leads.json` 里。

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](#环境要求)
[![Node.js](https://img.shields.io/badge/Node.js-20%2B-3C873A?logo=node.js&logoColor=white)](#环境要求)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

<p align="center">
  <img src="xiaohongshu/images/05_dashboard.png" alt="需求雷达：从公开需求到可跟进的线索清单（演示数据为合成）" width="660">
</p>

## 它由两部分组成

| 组件 | 运行在哪里 | 作用 |
|---|---|---|
| **获客技能 `demand-radar`** | WorkBuddy 或 DeepSeek Harness 对话中 | 生成全渠道中英文搜索计划；宿主联网搜索后入库、去重、评分；Agent 读原文复核；生成公开联系方式、回复草稿、报告和看板 |
| **获客工作台插件 `workbench/`** | DeepSeek Harness 左侧栏 | 搜索、筛选、查看线索详情；修改跟进状态、追加带时间的记录，原子写回 `leads.json` 并自动刷新 |

两者通过**同一个本地 `leads.json`** 连接。WorkBuddy 或 DeepSeek Harness 的获客脚本写入线索后，工作台自动显示；你在工作台里更新的状态和备注，命令行、报告和下一轮搜索也能立即读到。

```text
WorkBuddy / DeepSeek Harness 对话
              │ 执行获客技能（plan → 搜索 → import → review/annotate → report）
              ▼
       <你的数据目录>/leads.json
              ▲
              │ GET 读取 / POST 原子写回（仅本机 DSH 同源路由）
   DeepSeek Harness 左侧栏 · 获客工作台
```

## 核心特性

- **全渠道搜索计划**：抖音、快手、知乎、小红书、微博、贴吧、V2EX、闲鱼、猪八戒、招标采购、公众号、Reddit、X、LinkedIn、Upwork、Indie Hackers、Hacker News、Product Hunt、企业名录等 26 个渠道入口。
- **两种获客模式**：`demand` 找正在表达需求的人/公司；`company` 找符合画像的目标账户。
- **证据驱动，不自动骚扰**：规则评分只用于排序，必须复核原文；只写回复草稿，永不自动私信、群发或绕过登录。
- **数据可携带**：线索是普通 JSON；支持导出 CSV / JSON / XLSX、Markdown 报告、可写本地看板。无需数据库、API Key 或第三方 Python 包。
- **工作台常驻与一键获客**：DSH 左侧栏“需求雷达”随时打开；填写一次产品画像，点“开始获客”就会由 DSH 的后台会话加载随包技能、联网搜索、复核并写回线索；页面同时显示任务状态并自动刷新。
- **隐私与安全**：工作台仅使用本机需要登录的 DSH 路由；`enrich` 拒绝私网/云元数据地址并尊重 robots.txt；不发送遥测。本仓库不包含任何真实客户线索、联系方式或密钥。

## 环境要求

- WorkBuddy 或 DeepSeek Harness（仅用工作台时需要 DeepSeek Harness；已在 **DSH `0.4.0-rc.2`** 验证）
- DeepSeek Harness 中已配置可用的模型和联网搜索（工作台“一键获客”由它们执行；只查看线索不需要）
- Python 3.10+（获客技能运行；只用标准库）
- Node.js 20+（开发和运行工作台测试需要；直接使用已构建的插件无需 `npm install`）

## 安装

### 1. 一次安装 DSH 工作台和 `/demand-radar` 技能

打开 DeepSeek Harness 的 **插件（Plugins）→ 添加插件 / Add plugin**，在要求填写 npm 包名的输入框中输入：

```text
dsh-plugin-demand-radar-workbench
```

点击安装即可，和 `dsh-plugin-whale-pet` 等社区插件是同一种安装方式。无需 `git clone`、解压、`npm install` 或构建；插件无第三方运行时依赖、无安装脚本。命令行等价命令：

```bash
dsh plugin --profile <你的profile> add dsh-plugin-demand-radar-workbench
```

**从 `1.1.0` 起，这一个 npm 包同时提供两样东西**：左侧栏的 **需求雷达** 工作台，以及随包分发并在 DSH 启动时自动注册的 `demand-radar` 技能。`1.2.0` 又在工作台里加入 **一键获客**，`1.2.1` 修复了桌面端发起获客时的同源校验。安装后在左侧栏点击 **需求雷达**；新开或刷新会话，输入 `/` 应能看到 `demand-radar`。不需要再手动把技能复制到 `~/.dsh/skills`。需要 DSH `^0.4.0-rc.2`，更早版本未验证。

如果所在网络暂时访问不了 npm 官方源，可在“添加插件”中粘贴 Release 提供的直装 tarball 地址 `https://github.com/13278760361/demand-radar/releases/download/v1.2.1/dsh-plugin-demand-radar-workbench-1.2.1.tgz`；它和 npm 包内容一致。`1.0.0` 只包含工作台，`1.1.0` 加入了随包技能；请使用 `1.2.1` 或更新版本。

### 2. 单独安装获客技能（仅 WorkBuddy 或只用技能时）

**DeepSeek Harness**：安装上面的 `1.2.1` 或更新版插件后，`demand-radar` 已随包自动注册，直接输入 `/demand-radar` 即可，**不需要**再复制技能目录。只有不安装工作台、单独使用技能时，才需要解压技能包到用户级技能目录，或复制仓库里的 `demand-radar/`：

```powershell
# Windows PowerShell
New-Item -ItemType Directory -Force "$env:USERPROFILE\.dsh\skills" | Out-Null
Copy-Item -Recurse -Force .\demand-radar "$env:USERPROFILE\.dsh\skills\demand-radar"
```

macOS / Linux：

```bash
mkdir -p ~/.dsh/skills
cp -R ./demand-radar ~/.dsh/skills/demand-radar
```

重新打开 DSH 后，输入 `/` 应能看到 `demand-radar`，或在对话里直接说“用需求雷达帮我获客”。

**WorkBuddy**：打开 **技能 → 添加技能 → 上传技能 → 上传本地技能包**，选择 `demand-radar-skill-v1.1.0.zip`（也可以直接用 GitHub Release 下载的同一文件）。

### 3. 让脚本和工作台使用同一个线索库

工作台默认读取：

- Windows：`%USERPROFILE%\.demandradar\leads.json`
- macOS / Linux：`~/.demandradar/leads.json`

推荐给当前用户设置环境变量，然后**重新打开终端和 DeepSeek Harness**：

```powershell
[Environment]::SetEnvironmentVariable('DEMANDRADAR_HOME', "$env:USERPROFILE\.demandradar", 'User')
```

```bash
# macOS / Linux
export DEMANDRADAR_HOME="$HOME/.demandradar"
```

设置后，获客技能和命令行都会把线索写到这个目录；工作台读取的也是同一个 `leads.json`。也可以不设变量，始终给命令行显式传 `--home "$HOME/.demandradar"`。

如果线索已有自己的项目目录，也可以直接指定：

| 环境变量 | 值 | 说明 |
|---|---|---|
| `DEMANDRADAR_HOME` | 目录绝对路径 | 读写该目录下的 `leads.json` |
| `DEMANDRADAR_LEADS_PATH` | 文件绝对路径 | 优先级最高，直接指定 `leads.json` |

> 工作台和技能必须在同一个机器用户下运行。不要指向 `.demandradar-demo` 等演示目录，否则合成线索会混进真实跟进列表。

## 开始获客

### 方式一：在工作台里一键获客（`1.2.0`+，推荐 `1.2.1`）

1. 在 DSH 左侧栏打开 **需求雷达**。
2. 在“一键获客”里填写或修改产品/服务、产品说明、目标客户和客户搜索关键词；价值点、目标地区可选。画像保存在线索库旁的 `config.json`，不会清空线索或其他配置。
3. 点击 **开始获客**。DSH 会创建一个普通后台会话，自动加载随包的 `demand-radar` 技能，使用你在 DSH 中配置的模型和联网搜索，按“搜索 → 入库 → 复核 → 报告”完成一轮，并把结果写回同一个 `leads.json`。
4. 工作台显示“启动中 / 进行中 / 已结束 / 失败 / 已取消”，线索列表会自动刷新；可以取消本轮。详细搜索步骤和最终总结在左侧“未分组”中标题为“需求雷达获客 · 产品名”的会话里。

一键获客需要 DSH 中已配置可用模型和联网搜索。若任务停在等待权限、登录或补充信息，请在左侧会话处理；插件不会绕过验证码、登录或站点限制，也不会自动发送消息。画像内容会发送给你在 DSH 中配置的模型和搜索服务。

### 方式二：在对话中获客

直接对 WorkBuddy / DeepSeek Harness 说：

> 用需求雷达帮我获客。我卖的是【产品/服务】，核心价值是【……】，目标客户是【……】，客户常搜【关键词……】，重点地区【……】。请先跑一轮需求信号，核实后给我优先清单和回复草稿，不要自动发送。

Agent 会按 `demand-radar/SKILL.md` 执行：

1. `init`：建立产品画像
2. `plan --mode demand --limit 24 --json`：生成中英文、分渠道、分角度的搜索计划
3. 调用宿主的联网搜索工具；只导入真实相关结果，写入 JSON 后 `import`
4. `review` 取复核包，读原帖后用 `annotate` 保存 `qualified / maybe / reject`、理由、紧急度和个性化回复草稿
5. 可选 `enrich` / `contact` 补充公开商务联系方式，`draft` 生成模板草稿
6. `report` / `export` 输出 Markdown、离线 HTML、CSV/JSON/XLSX
7. 在 DSH 左侧栏工作台查看并更新状态、追加记录；或 `update --id ... --status contacted --append-note "..."`
8. 下一轮 `plan --mode demand --exclude-done --json`，避免重复搜索

先跑完全离线的合成演示：

```powershell
python .\demand-radar\scripts\demandradar.py demo --force
```

会在当前目录生成 `.demandradar-demo/exports/demo-report.html` 等文件，包含 14 条合成线索、抖音/快手示例、看板、Markdown 和 CSV；不会碰你的真实线索库。

## 工作台能做什么

- **总览**：线索总数、待跟进、语义复核通过、已进入跟进。
- **统计与筛选**：按跟进状态、评级、复核结论、分数区间、来源渠道显示数量并组合筛选。
- **搜索**：标题、摘要、作者、来源、链接、命中关键词/意向、评分理由、复核理由、回复草稿、公开联系方式、备注。
- **详情**：原文与摘要、评分分项、复核理由、个性化回复/模板草稿、联系方式、历史备注。
- **跟进**：修改 `new → reviewing → contacted → replied → qualified → won / ignored`；每次追加自动写成 `[YYYY-MM-DD HH:mm] 记录`，不覆盖旧备注；原子写回并在 2 秒内刷新。
- **一键获客**：填写画像后由 DSH 后台会话执行；显示状态、可取消；详细步骤在左侧会话中，线索仍写回同一份本地 JSON。
- **边界**：线索页面本身不删除线索、不改评分/复核/联系方式、不直接访问外部网络，也不会自动发消息。只有一键获客会通过你在 DSH 中配置的模型和联网搜索执行；你实际发出消息后才应标记“已触达”。

完整说明见 [`workbench/README.md`](workbench/README.md)。

## 仓库结构

| 路径 | 说明 |
|---|---|
| [`demand-radar/`](demand-radar/) | 获客技能源码：`SKILL.md`、Python 脚本、3 份参考手册、示例模板、106 项测试 |
| [`workbench/`](workbench/) | DeepSeek Harness 左侧栏工作台插件：一键获客任务、Host HTTP/存储、React 客户端、CSS、测试 |
| [`tools/build_dist.py`](tools/build_dist.py) | 重建独立技能 zip、含技能的 DSH 插件 tarball 与校验值 |
| [`.github/workflows/ci.yml`](.github/workflows/ci.yml) | GitHub Actions：Python 测试 + 插件构建/测试/清单检查 |
| [`xiaohongshu/`](xiaohongshu/) | 小红书发布文案与 6 张 3:4 设计图（可编辑 HTML/CSS） |
| [`xianyu/`](xianyu/) | 闲鱼上架文案与 6 张 1:1 商品图（可编辑 HTML/CSS） |
| `dist/` | 本地构建产物；不进入 Git，发布时上传到 GitHub Releases |

## 开发与测试

```powershell
# Python 技能（106 项，不依赖第三方包）
python -m unittest discover -s .\demand-radar\tests -v

# 工作台插件（无需 npm install）
Set-Location .\workbench
npm run build
npm test
npm run check

# 回到仓库根目录，检查实际 npm 负载
Set-Location ..
npm run check:pack
```

工作台的 38 项测试覆盖环境路径解析、随包技能读取与注册、一键获客画像保存与任务状态、会话启动/取消的模拟、快照读取、原子写回、时间戳备注、字段保留、并发写入、同源/方法/请求体验证、桌面端同源代理场景、页面/侧栏/语言生命周期；不会读写真实线索库，也不会调用真实模型。

重新生成发布包：

```powershell
python .\tools\build_dist.py
```

## 安全与已知边界

- 采集依赖宿主联网搜索的覆盖与配额。抖音、快手等是公开搜索索引查询，不是登录 App 内抓取；能搜到多少取决于平台公开覆盖与关键词。
- Agent 的语义复核仍可能出错；评分只是排序辅助，不代表已确认商机。
- URL 去重不会跨站合并同一条需求；公开页面抓取对登录墙、动态渲染、robots 禁止的站点会失败。
- 工作台使用 2 秒轮询而非系统文件通知；极端同时写入以最后一次原子替换为准。
- 不提供自动群发、私信机器人、买名单、代运营或保证成交；使用前请确认你的数据处理与外联符合适用法律、隐私要求和平台规则。
- 本仓库的演示、截图、发布素材全部使用**合成数据**；真实线索库目录已被 `.gitignore` 排除。

## License

[MIT](LICENSE)
