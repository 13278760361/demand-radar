# 需求雷达获客工作台 · DeepSeek Harness 插件

一个常驻在 DeepSeek Harness 左侧栏的本地获客工作台：直接读取并按需写回 demand-radar 的 `leads.json`，让 DeepSeek Harness / WorkBuddy 的获客结果、复核结论和你的跟进记录都在同一张工作台里。

- 包名：`dsh-plugin-demand-radar-workbench`
- 插件版本：`1.2.0`
- 已在 **DeepSeek Harness `0.4.0-rc.2`** 上验证；`package.json` 声明 `engines.dsh: ^0.4.0-rc.2`
- 无第三方运行时依赖、无构建时联网、无遥测

## 功能

- 左侧栏“需求雷达”入口，主区域打开工作台，切换会话后仍可随时回来。
- 工作台“一键获客”：填写产品画像，点击“开始获客”，由 DSH 后台会话加载随包的 `demand-radar` 技能，使用你配置的模型和联网搜索执行，并把线索写回同一个 `leads.json`；可取消，显示阶段与结束状态。
- 顶部总览：线索总数、待跟进、语义复核通过、已进入跟进。
- 统计与筛选：跟进状态、评级、复核结论、分数区间、来源渠道。
- 搜索：标题、原文摘要、作者、来源、链接、命中关键词/意向、评分理由、复核理由、回复草稿、联系方式、历史备注与采集补充；空格分隔多个词时需同时命中。
- 排序：优先跟进、分数降序、最近更新、最近入库。
- 线索详情：原文标题与链接、摘要、评分依据与分项、语义复核、个性化回复/模板草稿、公开联系方式、历史备注。
- 跟进操作：修改跟进状态，追加一条带本机时间戳的记录；原子写回同一个 `leads.json`，页面自动刷新。
- 每 2 秒轮询一次（仅页面可见时）；页面本身不访问外部网络、不调用模型、不发送消息。一键获客的检索与复核由 DSH 会话里的 Agent 按技能执行，也不自动发送消息。
- 随 npm 包携带 `demand-radar` 获客技能；从 `1.1.0` 起在 DSH 启动时自动注册，输入 `/demand-radar` 即可使用。

## 安装

> 适用于 DeepSeek Harness Desktop `^0.4.0-rc.2`。插件使用 DSH 自带运行环境，无需 `npm install`，也没有需要批准的安装脚本。

**一次安装工作台和技能（推荐，填 npm 包名，无需 `git clone`、无需解压）：**

1. 打开 DeepSeek Harness 的 **插件（Plugins）** 页面，点击 **添加插件 / Add plugin**。
2. 在“填入插件 npm 包名”输入框中输入：

   ```text
   dsh-plugin-demand-radar-workbench
   ```

3. 点击安装并等待 DSH 从 npm 下载、验证和启用。
4. 在左侧栏点击 **需求雷达**，在页面顶部填写产品画像后点击 **开始获客**；新开或刷新会话，输入 `/` 应能看到 `demand-radar`。从 `1.1.0` 起技能随插件一起注册，不需要手动复制到 `~/.dsh/skills`。

命令行等价写法：

```bash
dsh plugin --profile <你的profile> add dsh-plugin-demand-radar-workbench
```

如果所在网络暂时访问不了 npm 官方源，也可在“添加插件”中粘贴 Release 提供的 tarball 地址：

```text
https://github.com/13278760361/demand-radar/releases/download/v1.2.0/dsh-plugin-demand-radar-workbench-1.2.0.tgz
```

DSH 0.4 的“添加插件”支持 npm 包名、Git 地址、tarball 和本地目录；普通用户直接填上面的 npm 包名即可。若 DSH 已打开旧会话，安装后新开一个会话或重启桌面端即可加载新页面。卸载/禁用插件会移除侧栏入口、主页面、本地 HTTP 路由和随包注册的技能。

## 一键获客

1. 打开左侧栏 **需求雷达**。若已有 `config.json`，工作台会读取现有产品画像。
2. 点击 **填写 / 修改画像**，填写产品/服务名称、产品说明、目标客户、客户会搜的关键词；核心价值和目标地区可选。
3. 点击 **开始获客**。插件会把六项画像更新到线索库旁的 `config.json`（保留其他字段和全部线索），然后通过 DSH 的 Session Controller 创建一个普通会话，提示它加载 `demand-radar` 并执行一轮需求信号获客。
4. 工作台显示“创建会话 → 进行中 → 已完成 / 失败 / 已取消”，期间可继续使用其他页面，也可点击 **取消本轮**。结束后线索列表自动刷新；新增数量会显示在状态里，完整步骤和最终总结在左侧“未分组”中标题为“需求雷达获客 · 产品名”的会话里。

一键获客需要你在 DSH 中配置可用的模型和联网搜索。画像会被发送给这些服务；如果 Agent 需要你确认权限、补充信息或处理登录/验证码，请到左侧该会话继续。插件不会绕过登录、验证码或站点限制，不会自动发送消息、加好友或群发。

状态保存在当前 DSH Host 进程内；DSH 重启后不会恢复“正在运行”的显示，但已经创建的会话和已写入的线索仍在。

## 连接你的线索库

插件在启动时解析唯一的线索文件，优先级如下：

| 顺序 | 设置 | 含义 |
|---|---|---|
| 1 | 环境变量 `DEMANDRADAR_LEADS_PATH` | 直接指定一个 `leads.json` **文件**的绝对路径 |
| 2 | 环境变量 `DEMANDRADAR_HOME` | 指定一个 **目录**，插件读取其中的 `leads.json` |
| 3 | 默认值 | Windows：`%USERPROFILE%\.demandradar\leads.json`；macOS/Linux：`~/.demandradar/leads.json` |

环境变量在插件启动时读取。修改后需要重启 DeepSeek Harness；如果不想改环境变量，请把线索库放在默认目录。

### 推荐：和获客脚本共用默认目录

PowerShell（Windows）：

```powershell
[Environment]::SetEnvironmentVariable('DEMANDRADAR_HOME', "$env:USERPROFILE\.demandradar", 'User')
# 重新打开终端和 DeepSeek Harness 后生效
python demandradar.py init --product-name "..." --product-desc "..." --customer-profile "..." --keywords "..."
```

macOS / Linux：

```bash
export DEMANDRADAR_HOME="$HOME/.demandradar"
python demandradar.py init --product-name "..." --product-desc "..." --customer-profile "..." --keywords "..."
```

`demand-radar` 的命令行在未传 `--home` 时会读取 `DEMANDRADAR_HOME`；也可以始终显式写 `--home "$HOME/.demandradar"`。这样 WorkBuddy 或 DeepSeek Harness 执行的 `init / plan / import / annotate / update` 都会写入工作台正在读取的同一个文件。

如果团队已有独立的线索目录，设置为该目录即可：

```powershell
[Environment]::SetEnvironmentVariable('DEMANDRADAR_HOME', 'D:\my-project\.demandradar', 'User')
# 或直接指向文件
[Environment]::SetEnvironmentVariable('DEMANDRADAR_LEADS_PATH', 'D:\my-project\.demandradar\leads.json', 'User')
```

不要指向演示/测试目录；合成线索和真实客户混在一起会误导跟进判断。

## 工作台与命令行如何同步

- 数据源只有 `leads.json` 一个文件；工作台不会创建独立数据库或云端副本。
- 一键获客的画像保存在同目录的 `config.json`；只更新 `product.name`、`product.description`、`product.value_proposition`、`target.customer_profile`、`target.keywords`、`target.regions`，其余字段保留。
- 命令行 `import / annotate / update` 写入后，打开的工作台最多 2 秒内自动显示更新。
- 页面保存时只改所选线索的 `status`、`notes`、`updated_at` 与库根 `version`、`updated_at`，其他字段保持原值。
- 新记录自动写成 `[YYYY-MM-DD HH:mm] 你的记录` 并追加到 `notes`，不覆盖旧备注；单条最多 1000 字符。
- 写入使用同目录临时文件和原子替换；写前发现命令行已更新文件会重读并重试，避免覆盖新线索。
- 文件不存在或 JSON 无效时页面报错并保留上次成功快照，不会创建空库或回退到演示数据。

跟进状态：`new` 新线索 → `reviewing` 复核中 → `contacted` 已触达 → `replied` 已回复 → `qualified` 已确认商机 → `won` 已成交，或 `ignored` 已忽略。只有你本人实际发送消息后，才应标为“已触达”。语义复核结论 `review.verdict` 与跟进状态是两个独立维度。

## 安全边界

- Host 注册一个需要 DSH 登录会话的精确路由：`/api/dsh-demand-radar-workbench/leads`；读取用同源 `GET`，保存用同源 `POST application/json`。
- 保存接口拒绝跨源、非 JSON、超长请求体（>32 KiB）与未授权字段；仅接受 `id`、可选 `status` 与追加 `note`。
- 不提供删除线索、修改评分/复核/联系方式、批量外联或通用文件读写。
- 页面文本由 React 作为文本节点渲染，不执行线索里的 HTML/脚本；外部链接只接受 `http/https`。
- 工作台不会自动发消息、加好友、群发或调用外部服务；公开可见线索的真实性仍由人工核实。

## 开发与验证

需要 Node.js 20+，没有第三方依赖。

```bash
cd workbench
npm run build     # 将 src/client.css 内联到 src/client.js，生成 client.js
npm test          # 配置解析、随包技能、一键获客、线索库读写/并发、HTTP 同源校验、生命周期
npm run check     # 清单、导出入口、locale、图标、主题令牌、运行时语法
```

测试全部用系统临时目录中的合成线索，不读取真实客户数据。构建后的 `client.js` 已提交，安装者不需要执行 `npm run build`。npm 发布目标是仓库根目录的包，它会同时包含 `workbench/` 和 `demand-radar/`；`workbench/package.json` 只是开发清单，保持 `private: true`，不要再单独发布。

## 已知边界

- 采用页面可见时的 2 秒轮询，不是操作系统级文件通知。
- 工作台与命令行各自原子替换文件；极端同时写入仍可能以最后一次原子替换为准。
- 时间戳使用 DSH Host 所在机器的本地时区（精确到分钟）；`updated_at` 为 UTC ISO 时间。
- 线索正文可能来自公开网页，工作台只展示，不验证其真实性。

MIT License。
