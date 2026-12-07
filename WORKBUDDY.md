# WorkBuddy 自动化 Agent 配置模板

> 用途：让 WorkBuddy 每天自动读取「泡泡玛特社媒热度雷达」的产出，生成研判简报、提示异动、追踪观点。
> 用法：把下面【方案 A】或【方案 B】的提示词整段复制，发给 WorkBuddy，并说一句「帮我建一个每天 9:30 的自动化任务」。
> 角色定位：这个 Agent 承担的是**投资委员会秘书「小研」的会前备料**工作——备料、记录、汇总分析、观点追踪、提醒定期开会，不代替委员投票。

---

## 方案 A · GitHub 版（2026-12-07 起启用，推荐）

> 腾讯云服务器已下线。采集改由 GitHub Actions 完成，产出直接提交到仓库并公开读取，
> 不再需要任何常开服务器、公网 IP 或防火墙规则。

```
读取以下两个地址（用 WebFetch / HTTP 读取，不要凭记忆编内容）：
- https://raw.githubusercontent.com/rainbow95629/popmart-radar/main/output/data.json
- https://raw.githubusercontent.com/rainbow95629/popmart-radar/main/output/report_latest.md

按下面结构输出一份简体中文《泡泡玛特社媒热度日报》，控制在 400 字以内：

1【数据体检】先说明本次数据模式（demo / live）、生成时间、三个平台各有多少条内容、
  哪些字段缺失。若 mode=demo，开头必须用一行加粗写明"这是模拟数据，不可用于决策"。
  若 errors 非空，逐条列出，并明确说明程序没有用假数据填补。

2【核心数字】近 7 日热度、7 日动能（上升用红色语义、下降用绿色语义表述）、
  抽样声量份额 SOV、相对渗透指数。每个数字后面用一句话标注口径。

3【IP 异动】列出热度 Top 5 的 IP 及内容数，重点指出相比上一期新进入榜单 / 明显上升的 IP。

4【叙事变化】根据 keywords 与 topics 的高频词，判断讨论重心是否从
  「新品/联名/溢价/黄牛」向「跌价/二手/真假/维权」等方向迁移，只做客观描述，不臆测原因。

5【异动提醒】满足以下任一条件时单独标出并加⚠️：
  - 近 7 日热度较前 7 日变化绝对值 ≥ 30%
  - 某单个 IP 内容数占比 ≥ 60%（讨论过度集中）
  - 某平台内容数 = 0（数据链路可能断了）
  - SOV 单日较 7 日均值偏离 ≥ 15 个百分点

6【待办】给出 1–2 条具体动作，例如"补录公众号阅读量"、"核实某条高热内容是否为官方投放"。

硬约束（必须遵守）：
- 所有结论只能引用上述文件里真实存在的数字，禁止推算、补全、臆造任何未提供的字段；
- 明确区分「抽样声量份额 SOV」与「真实品牌渗透率」，禁止把相对渗透指数写成真实渗透率，
  禁止把它用于估值或买卖建议；
- 公众号阅读量、小红书浏览量缺失时写"未获得"，不得写成 0；
- 文末固定一行：本简报基于公开社媒抽样数据，仅供研究参考，不构成投资建议。
```

> **时序**：GitHub Actions 每天北京时间 09:10 / 21:10 采集；`schedule` 在高峰时段可能延后几分钟，
> raw.githubusercontent.com 还有短时 CDN 缓存。建议把每日自动化放在 **09:40 之后**。
> 若读到旧内容，在 URL 末尾加 `?ts=<当前 Unix 时间戳>` 破缓存。
> 采集失败时「发布前门禁」会拦下提交，公开文件保留上一期、`generated_at` 不刷新，
> 前置检查会照常判定「今日数据未就绪」，不会用历史数据假装成今日数据。

## 方案 B · 本机版（不部署服务器，离线兜底）

```
读取本地文件（用文件读取工具，不要用记忆里的旧内容）：
- /Users/yuanmiaodemac/WorkBuddy/2026-11-05-16-35-19/popmart-radar/output/data.json
- /Users/yuanmiaodemac/WorkBuddy/2026-11-05-16-35-19/popmart-radar/output/report_latest.md

先执行 `/Users/yuanmiaodemac/WorkBuddy/2026-11-05-16-35-19/popmart-radar/.venv/bin/python main.py --live`
（若 .venv 不存在则用 python3），等待采集完成后再读上面的文件。

然后按【方案 A】第 1–6 条的结构输出《泡泡玛特社媒热度日报》，
并遵守同样的硬约束。
```

> 本机版把「采集 + 分析」合成一条自动化，作为 GitHub Actions 之外的**离线兜底**。
> 它要求那个时间点电脑是开着的；日常以方案 A 为主，本机版只在 Actions 长时间失败时使用。
> 本机跑完想同步到线上，执行 `bash scripts/publish_local.sh`（采集 → 门禁 → 导出 → 推送）。

---

## 每周复盘模板（可另建一条每周一 9:00 的自动化）

```
读取当天的 https://raw.githubusercontent.com/rainbow95629/popmart-radar/main/output/report_latest.md
与 data.json；历史序列见仓库 `output/` 的历次提交（git log）与 `data/history.jsonl`。
核对采集是否连续，可看仓库 Actions 页的运行记录，或每次运行上传的 radar-logs 日志产物。

输出《泡泡玛特社媒周报》：
1. 本周热度趋势（与上周对比），列出上升/下降最快的 3 个 IP；
2. SOV 与相对渗透指数的周内变化，明确标注"抽样口径、未校准"；
3. 关键词叙事迁移（新品/联名 → 二手/跌价 等）；
4. 数据质量：三平台覆盖率、缺采天数、采集错误次数；
5. 【观点追踪】把本周结论与上周结论对照，指出哪些判断被验证、哪些被证伪；
6. 【会议提醒】提醒用户是否该召开一次投资委员会会议，并把本周数据整理成会前备料要点。

硬约束同方案 A；禁止臆造数据，禁止把声量指标写成财务指标。
```

---

## 建议的异动阈值（可按你的偏好调整）

| 触发条件 | 提醒级别 |
|---|---|
| 7 日热度变化 ≥ 30% | ⚠️ 重点提醒 |
| 单 IP 内容占比 ≥ 60% | ⚠️ 讨论过度集中 |
| 任一平台连续 2 天 0 条 | ⚠️ 数据链路异常，先查日志 |
| SOV 偏离 7 日均值 ≥ 15pp | ⚠️ 口径或真实异动，需人工复核 |
| mode = demo | 🚫 一律标注「模拟数据，不可用于决策」 |

---

## 和小研（投资委员会秘书）的职责衔接

- **会前备料**：日报/周报自动沉淀为会议材料，重点提供 IP 热度、叙事变化、数据缺口三项；
- **会中记录**：委员若引用社媒热度作为论据，秘书需提示"该指标为抽样口径，非销量/渗透率"；
- **会后追踪**：把委员对某个 IP 的判断登记下来，下周用实际声量变化做验证/证伪；
- **提醒权**：当出现重大异动或连续缺采时，主动提醒用户考虑临时召开会议。

---

##  troubleshooting（自动化不工作时）

1. 先看仓库 **Actions 页** → `泡泡玛特雷达 · 采集与发布`，确认当天 09:10 那次是否成功；失败就点开步骤看日志，或下载 `radar-logs` 运行日志产物。
2. 打开 `https://raw.githubusercontent.com/rainbow95629/popmart-radar/main/output/data.json`，确认 `generated_at` 是北京时间当天；不是当天 = 采集失败或被发布门禁拦下，按规则只报「今日数据未就绪」，**绝不用历史数据补**。
3. 最常见原因：B站对 GitHub Actions 境外出口 IP 返回风控（`errors` 里会出现 B站采集失败）。此时在 Actions 页点 `Run workflow` 手动重跑；或用本机 `bash scripts/publish_local.sh` 走境内网络补一次。
4. 若长期读到旧内容：raw CDN 缓存，URL 末尾加 `?ts=<当前 Unix 时间戳>` 破缓存；并确认自动化触发时间晚于 09:40。
5. GitHub 对 60 天无任何活动的仓库会自动停用 `schedule`；若发现定时任务消失，去 Actions 页重新启用或手动跑一次。
6. 让 WorkBuddy 帮你创建/修改这条自动化，不用自己填。

---

## 当前部署配置（2026-12-07 起 · GitHub 无服务器架构）

| 项 | 值 |
|---|---|
| GitHub 仓库 | `rainbow95629/popmart-radar`（公开） |
| 数据接口 | `https://raw.githubusercontent.com/rainbow95629/popmart-radar/main/output/data.json` |
| 简报 | `https://raw.githubusercontent.com/rainbow95629/popmart-radar/main/output/report_latest.md` |
| 看板 | `https://rainbow95629.github.io/popmart-radar/dashboard.html`（Pages 需在仓库设置里启用一次） |
| 定时采集 | GitHub Actions `schedule`：UTC 01:10 / 13:10 = 北京 09:10 / 21:10 |
| 历史持久化 | `data/history.jsonl`（文本快照随仓库提交；跑前 restore、跑后 export） |
| 时间口径 | `core/clock.py` 显式 UTC+8，workflow 同时设 `TZ=Asia/Shanghai` |
| 发布门禁 | `scripts/check_output.py`：本次没真实采到就不提交、不刷新 `generated_at` |
| 腾讯云 | 已下线；`deploy/tencent_cloud_setup.sh` 与 `scripts/setup_cron.sh` 仅作历史归档 |

> **迁移说明**：原服务器上的 60 天真实历史库随机器下线已不可恢复，新架构从首次成功采集起重新积累；
> 60 日窗口与 7 日动能在积累满 14 天前不具备完整可比性，禁止用旧简报数字回填。
> 自动化前置检查不变：接口不可达或 `generated_at` 不是当天时，只报「今日数据未就绪」，绝不编造数字。
> 想暂停日报：对 WorkBuddy 说「暂停泡泡玛特日报自动化」即可。
