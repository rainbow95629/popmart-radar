# 泡泡玛特社媒热度雷达 · 傻瓜式部署说明书

> 面向完全不会编程的人。所有命令都可以直接复制粘贴。
> 现行架构分 4 个阶段：**本机跑通 → 接数据 → 上 GitHub（无服务器）→ 接 WorkBuddy**。
> 建议按顺序做，每一步都有"怎么算成功"的验收标准。

---

## 架构变更公告（2026-12-07 · 必读）

**腾讯云服务器 `152.136.105.232` 已下线，不再使用。** 原第 4 章（部署到腾讯云）、
`deploy/tencent_cloud_setup.sh`、`scripts/setup_cron.sh` 全部**作废，仅作历史归档**；
文档里所有 `http://152.136.105.232:8080/...` 地址都不要再访问。

现行架构：**GitHub Actions 定时采集 → 仓库存历史与产出 → raw / Pages 公开读取**，
零服务器、零公网 IP、零防火墙、零 API Key、零费用。

| 用途 | 新地址 |
|---|---|
| 数据接口（自动化读） | `https://raw.githubusercontent.com/rainbow95629/popmart-radar/main/output/data.json` |
| 中文简报（自动化读） | `https://raw.githubusercontent.com/rainbow95629/popmart-radar/main/output/report_latest.md` |
| 在线看板 | `https://rainbow95629.github.io/popmart-radar/dashboard.html`（Pages 需在仓库设置里启用一次） |
| 定时采集 | GitHub Actions：北京时间每天 09:10 / 21:10 |
| 一键补采（本机兜底） | `bash scripts/publish_local.sh` |

> **历史数据说明**：原服务器上的 60 天真实数据库随机器下线已不可恢复。
> 新架构从首次成功采集起重新积累，60 日窗口与 7 日动能在攒满 14 天前不具备完整可比性，
> **禁止用旧简报数字回填**。每日自动化的前置检查不变：接口不可达或 `generated_at`
> 不是北京时间当天，只报「今日数据未就绪」，绝不编造数字。
>
> 完整新架构说明见本文末尾 **「附录 A · GitHub 无服务器部署」**。

---

## 历史进度归档（2026-11-06 16:00 · 旧腾讯云架构，已停用）

| 项目 | 状态 |
|---|---|
| 项目代码 + 说明书 | ✅ 本机实测跑通 |
| 公网 IP | ✅ `152.136.105.232`，服务器在线 |
| 服务器部署 | ✅ `install.sh` 体检全通过、B站真实采集成功、cron 每天 09:10 / 21:10 |
| 网页服务（8080） | ✅ `popmart-web`（Python 静态服务）运行中，三个地址外网实测均 HTTP 200 |
| 防火墙 | ✅ TCP 8080 已放行 |
| 每日简报自动化 | ✅ **已启用**，每天 09:30 北京时间，下次运行 2026-11-07 09:30 |
| 线上数据 | ✅ `live` 真实数据，2026-11-06 15:33 生成，341 条 B站 内容、0 错误 |
| 公众号 / 小红书补录 | ⬜ **唯一待办**（按第 3 章；不补也能出关键词和产品热度） |

### 日常怎么用

- **看板**：http://152.136.105.232:8080/dashboard.html
- **每天 09:30** 会自动生成一份中文简报（投资委员会秘书「小研」备料）。若提示「今日数据未就绪」，说明当天 cron 没跑或接口挂了，按第 8 章排查。
- **想立刻重新采集**：服务器 Shell 里 `cd /opt/popmart-radar && bash scripts/run.sh --live`
- **网页打不开**：`sudo systemctl restart popmart-web`（详见 4.3 章急救块）。**不要再用 nginx**。
- **想暂停每日简报**：对 WorkBuddy 说「暂停泡泡玛特日报自动化」即可。

> 下面这 4 步是**首次部署的原始命令，已经全部执行完毕**，仅换服务器重装时才需要重做。

**第 1 步：先把压缩包传上去（漏了这步，后面会全部报错）。**
控制台 → 轻量应用服务器 → 点「登录」打开网页终端。

⚠️ **先在终端里粘一行 `cd ~` 并回车**（`/opt` 归 root 管，普通用户没写权限；上传到 /opt 会提示「上传路径 /opt 无写权限」）。
看到提示符变成 `:~$` 后，再把 `popmart-radar.zip` 从 Mac **直接拖进黑色窗口，松手**，等进度到 100%。
若上传框里有「目标上传目录」，填 `/home/ubuntu`（或 `/tmp`），**不要填 /opt**。
（或点终端窗口**左上角的上传/下载图标** → 「上传」→「本地上传」→ 选中 zip → 确定。）

**第 2 步：粘贴下面这一整块**（会自动找到压缩包，不管它在哪、叫什么名字）：

```bash
cd /opt
ZIP=$(find /home /root /tmp /opt -maxdepth 4 -type f -iname '*.zip' 2>/dev/null | head -n 1)
if [ -z "$ZIP" ]; then echo "❌ 没找到压缩包：请把 popmart-radar.zip 拖进这个窗口再重试"; else
echo "✅ 找到压缩包：$ZIP"
sudo rm -rf /opt/popmart-radar
sudo unzip -q -o "$ZIP" -d /opt
if [ ! -f /opt/popmart-radar/main.py ]; then sudo mv /opt/popmart-radar/popmart-radar/* /opt/popmart-radar/ 2>/dev/null; fi
sudo chown -R $(whoami) /opt/popmart-radar
cd /opt/popmart-radar || exit 1
sudo bash deploy/tencent_cloud_setup.sh
bash scripts/install.sh
bash scripts/run.sh --live
bash scripts/setup_cron.sh
fi
```

> 看到 `✅ 找到压缩包`、`✓ 环境配置完成`、`✓ 安装完成！`、两条定时任务，就算成功。
> 如果只出现 `❌ 没找到压缩包`，说明第 1 步没传成功，回去重拖一次即可，**不用重买服务器、不用重装**。
> 命令含义见第 4.2–4.6 章。

**第 3 步（✅ 已完成）：放行端口。** 控制台 → 你的实例 → 「防火墙」→「添加规则」：应用类型「自定义」、协议 `TCP`、端口 `8080`、来源 `0.0.0.0/0`（先这样验证能否打开，之后再按 4.7 章收紧）。**这一步最容易漏。**

**第 4 步（✅ 已完成）：验证并启用自动化。** 浏览器打开 `http://152.136.105.232:8080/dashboard.html` 和 `http://152.136.105.232:8080/data.json`，两个都能打开；每日简报自动化已于 2026-11-06 启用，每天 09:30 运行。

> 🔍 **分不清是防火墙还是程序没起？** 在服务器网页终端里跑：
> `curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8080/dashboard.html`
> 返回 `200` → 程序完全正常，只差防火墙第 2 步；返回 `000` 或连接被拒 → 回看第 4.3 章，检查部署脚本是否报错。

---

## 第 0 章 · 先花 3 分钟读完这章（决定你的预期）

### 0.1 一句话结论

这套系统能**每天自动**帮你做三件事：

1. 抓 **B站** 上和泡泡玛特相关的视频，提取每篇的标题/标签关键词、播放量、点赞、评论、收藏、弹幕；
2. 把你提供的 **公众号文章** 和 **小红书笔记** 数据（手动导出或授权接口）汇总进来，提取关键词；
3. 算出 **产品/IP 热度榜、关键词榜、热度趋势、声量份额（SOV）、渗透率代理指数**，生成一个网页看板 + 一份中文简报，供你和 WorkBuddy 每天分析。

### 0.2 必须说清楚的真话（很重要）

**微信公众号和小红书的"阅读量"，技术上并不对第三方开放。** 这不是我没写好，是平台规则决定的。谁跟你说能免费自动抓到，要么在骗你，要么在违规爬取（可能封号、数据也不准）。

| 平台 | ✅ 能稳定拿到 | ❌ 拿不到 | 解决办法（本方案已实现） |
|---|---|---|---|
| **B站** | 标题、简介、标签、发布时间、播放量、点赞、评论、收藏、弹幕、UP主 | 分享数、完播率、粉丝画像 | **已全自动、免费、合规公开接口**，不用你做任何事 |
| **微信公众号** | 文章标题、发布时间、摘要 → 可提取关键词 | **阅读量/在看数**（微信官方数据接口只对你自己运营的认证号开放，竞品号拿不到） | ①把文章链接填进一个文件就能自动提关键词；阅读量从后台/合规数据商导出后填 CSV ②或购买合规第三方数据 API |
| **小红书** | 点赞、收藏、评论、分享（需从后台或合规工具导出） | **浏览量/阅读量**（平台公开页面根本不显示这个数） | ①从创作者后台 / 千瓜 / 新红 / 新榜导出 CSV 放进指定目录 ②或企业资质申请官方开放平台 API |

程序对拿不到的字段**一律留空显示"—"，绝不填 0、绝不编造估算值**。看板里专门有一张"平台数据覆盖度"表告诉你缺了多少。

### 0.3 关于"推算品牌渗透率"——请务必看

营销学上的品牌渗透率 = 目标人群中买过/用过该品牌的比例，需要**消费者调研**或**会员数据**才能算。社交媒体声量**推不出真实渗透率**，两者不是一回事。

所以本系统给的是两档，绝不冒充：

- **默认**：「相对渗透指数」（首日 = 100），只看趋势，看板上明确标注"未校准，仅趋势"；
- **可选**：如果你在 `config.json` 里填入一个外部锚点（例如财报披露的中国内地累计注册会员数，或第三方调研渗透率）+ 对应日期，程序会按声量份额线性外推一个**代理估算值**，并强制标注"误差可能很大，禁止直接用于估值模型"。

想把它变成能进估值模型的数字，正确做法是：拿财报会员数/营收做锚点，用多期数据做回归标定，再用调研数据交叉验证。这件事 WorkBuddy 可以帮你做，但**不能靠社媒爬虫凭空算出来**。

### 0.4 合规提醒

程序只采集平台**公开展示**的内容数据，不登录、不绕风控、不抓个人信息，且默认每个请求间隔 2 秒、每天只跑 2 次。请遵守各平台用户协议；如用于商业用途，请自行确认已获得相应数据授权。

---

## 第 1 章 · 项目里都有什么

| 文件 / 目录 | 作用 | 你要不要改 |
|---|---|---|
| `main.py` | 主程序入口 | 不用改 |
| `config.json` | **唯一常改的文件**：品牌词、产品词、品类词、权重、渗透率锚点 | ✅ 会改 |
| `core/` | 网络、数据库、关键词、指标、看板生成 | 不用改 |
| `collectors/` | 三平台采集器 + 演示数据生成器 | 不用改（除非接付费 API） |
| `data/manual/` | 你手动放数据的地方（公众号链接、阅读量、小红书 CSV） | ✅ 会放 |
| `data/radar.db` | 自动生成的数据库，所有历史数据在这里 | 别删 |
| `output/dashboard.html` | **看板**，双击就能用浏览器打开 | 看 |
| `output/report_latest.md` | 中文简报，给 WorkBuddy 读 | 看 |
| `output/data.json` | 结构化数据，给 WorkBuddy / 其他程序读 | 看 |
| `scripts/install.sh` | 一键安装 | 跑一次 |
| `scripts/run.sh` | 一键运行 | 常用 |
| `scripts/setup_cron.sh` | 设置每天定时自动跑 | 跑一次 |
| `deploy/tencent_cloud_setup.sh` | 腾讯云服务器环境配置 | 上云时跑一次 |
| `WORKBUDDY.md` | WorkBuddy 自动化 Agent 的提示词模板 | 复制用 |
| `logs/` | 运行日志，出问题来这里看 | 排错看 |

---

## 第 2 章 · 阶段一：在自己电脑上 5 分钟跑通（先别碰腾讯云）

> 这一步的目的：**先证明程序确实能跑**，再上云。别跳。

### 2.1 打开终端

- Mac：按 `Command + 空格`，输入「终端」，回车。
- Windows：本方案建议在腾讯云 Ubuntu 上跑；本机 Windows 需先装 WSL，对小白不推荐。

### 2.2 进入项目目录

有个最省事的办法：**在终端输入 `cd `（cd 后面加一个空格），然后用鼠标把 `popmart-radar` 文件夹拖进终端窗口，再按回车。**

或者直接复制（把路径换成你实际解压的位置）：

```bash
cd ~/WorkBuddy/2026-11-05-16-35-19/popmart-radar
```

验证是否进对了：

```bash
ls
```

应该能看到 `main.py  config.json  core  collectors  scripts  data  output` 这些名字。

### 2.3 一键安装 + 自动体检 + 演示跑一遍

```bash
bash scripts/install.sh
```

这一步会自动做：检查 Python → 建独立运行环境 → 初始化数据库 → **环境体检** → **用模拟数据完整跑一遍**。

> 程序核心**零第三方依赖**，安装过程**不联网装包**，所以不会卡住也不会报"缺库"。
> `requirements.txt` 里的 jieba 只是可选的长尾词增强（`WORKBUDDY.md` 和排错章节有说明），装不装都能正常跑。

**怎么算成功**：最后出现 `✓ 安装完成！`，并且体检里第 7 项显示 `✓ 连通，code=0，返回 20 条（B站数据可用）`。

> 体检里 B站 那一项如果暂时失败（网络波动/临时风控），不影响后面，也不是程序坏了，稍后重跑 `python3 main.py --validate` 即可。

### 2.4 看效果

在访达（Finder）里打开 `output` 文件夹，**双击 `dashboard.html`**，浏览器会打开一个完整看板：KPI 卡片、热度趋势折线图、IP 热度榜、关键词、SOV、渗透率指数、内容明细表。

> 此时顶部有红色横幅 **「演示数据 / 请勿用于决策」**。这是故意的：这些数字是程序生成的模拟数据，只用来证明图表、计算、网页全都正常。

### 2.5 切换到真实数据

```bash
bash scripts/run.sh --live
```

第一次真实采集大约 **2～4 分钟**（要一个一个词慢慢请求，避免被平台风控）。完成后刷新浏览器里的 `dashboard.html`，红色横幅会变成绿色 **「真实采集」**，数字来自真实 B站 数据。

再确认一次数据库状态：

```bash
python3 main.py --status
```

会显示类似 `真实数据分平台：{'bilibili': 371}`，说明真数据已入库。

### 2.6 本章验收清单

- [ ] `bash scripts/install.sh` 显示 `✓ 安装完成！`
- [ ] 双击 `output/dashboard.html` 能看到完整图表
- [ ] `bash scripts/run.sh --live` 跑完无报错，横幅变成「真实采集」
- [ ] `python3 main.py --status` 显示 B站 有数据

---

## 第 3 章 · 阶段二：把三个平台的数据接进来

### 3.1 B站 —— 已经全自动，你只需要改词

打开 `config.json`（用「文本编辑」或 VS Code 都行，改完记得保存），找到：

```json
"brand_keywords": ["泡泡玛特", "POPMART", "Labubu", "拉布布", "THE MONSTERS"],
"category_keywords": ["盲盒", "潮玩", "谷子", "手办", "搪胶毛绒"],
"pages_per_keyword": 2
```

- `brand_keywords`：品牌相关搜索词，用来抓"品牌讨论"；
- `category_keywords`：**品类词**，用来构造 SOV 的分母（很重要，别删）；
- `pages_per_keyword`：每个词抓几页（每页 20 条）。改大 → 数据更多但更慢、更容易被风控，建议保持 2。

想加新 IP（比如出了个新系列），在 `products` 里加一行即可：

```json
"新产品名": ["别名1", "别名2", "英文名"]
```

> 注意：JSON 里**不能有注释**，最后一项后面**不能有逗号**。改坏了程序会提示 `config.json 格式错误`，把改动撤回即可。改完运行 `python3 main.py --validate` 能立刻检查。

### 3.2 微信公众号 —— 免费半自动（推荐）

**能自动做的**：只要你把文章链接列出来，程序会自动抓标题、发布时间、摘要，并提取关键词。

**第 1 步：找链接**。在微信里打开泡泡玛特公众号的某篇文章 → 右上角 `…` → 「复制链接」。

**第 2 步：打开** `data/manual/wechat_links.json`，把链接填进去（格式照抄 `wechat_links.example.json`）：

```json
[
  {
    "url": "https://mp.weixin.qq.com/s/你复制的真实链接",
    "title": "",
    "date": "",
    "summary": ""
  },
  {
    "url": "https://mp.weixin.qq.com/s/第二篇链接",
    "title": "",
    "date": "",
    "summary": ""
  }
]
```

`title` / `date` / `summary` 留空也没关系，程序会自己去文章页抓；如果抓不到（微信偶尔拦截），你手填上去就行。

**第 3 步（可选）：补阅读量**。打开 `data/manual/wechat_reads.csv`，一行一篇：

```csv
url,date,title,reads,likes,comments,shares,source
https://mp.weixin.qq.com/s/你复制的真实链接,2026-11-01,LABUBU新品发售,82341,612,88,240,公众号后台导出
```

`url` 必须和上面 JSON 里**完全一致**。没有的数字留空即可（两个逗号之间什么都不写）。

**第 4 步**：`bash scripts/run.sh --live`，看板里"微信公众号"那一行就有数了。

> 如果你懒得一篇篇复制：可以直接买合规数据服务（新榜、清博、极致了等），把 `config.json` 里 `wechat.third_party_api.enabled` 改成 `true`，填上 `endpoint` 和 `api_key`。不同服务商字段名不一样，改 `collectors/wechat.py` 顶部的 `THIRD_PARTY_FIELD_MAP` 对照一下即可（这个文件里有注释）。这一步不懂就直接问 WorkBuddy。

### 3.3 小红书 —— CSV 导入（推荐）

**第 1 步**：从创作者后台（自己的号）或千瓜 / 新红 / 新榜声量通导出 CSV。**不要自己写爬虫**，小红书风控很严，封号且数据不稳。

**第 2 步（推荐）：先用导入校验工具检查，再写入。** 不同服务商的导出列名五花八门，直接塞进目录可能读不到。工具会报告列映射、填充率、未识别列，确认无误再落盘：

```bash
# 预览（默认不写任何文件）
python3 scripts/import_csv.py --input ~/Downloads/千瓜导出.csv --schema xhs

# 确认映射无误后写入（自动备份原文件）
python3 scripts/import_csv.py --input ~/Downloads/千瓜导出.csv --schema xhs --write
```

- 支持 UTF-8 / GBK 编码；中文列名（发布时间/笔记标题/点赞数…）与常见英文列名自动识别。
- 未识别的列会**明确列出**、不会静默丢弃；若有列没认出来，用 `--map "原始列名=author"` 手工指定（可重复）。
- 缺失字段一律留空，**不填 0、不估算**；`views` 列天然留空（小红书不公开浏览量）。
- 公众号阅读量同理，把 `--schema` 换成 `wechat_reads`。

**第 2 步（备选）：手工整理**。若导出文件列名已经很规整，也可以直接整理进 `data/manual/xhs_notes.csv`，列名可以中英文，程序都认。格式照抄 `xhs_notes.example.csv`：

```csv
date,title,url,author,likes,collects,comments,shares,views,content
2026-11-01,LABUBU 搪胶开箱分享,https://...,某某博主,3200,1400,210,85,,新品发售 拉布布 开箱 隐藏款
```

- 列名对照：`date`=日期、`title`=标题、`likes`=点赞、`collects`=收藏、`comments`=评论、`shares`=分享、`views`=浏览量、`content`=正文；中文列名「日期/标题/点赞/收藏/评论/分享/浏览量/正文」也认。
- **`views` 那一列留空是正常的**——小红书不公开浏览量。空着就空着，别填 0。
- 只有标题也能跑，关键词照常提取，互动指标显示"—"。

**第 3 步**：`bash scripts/run.sh --live`。

> 企业用户若已拿到小红书开放平台 / 合规数据商授权：把 `xiaohongshu.third_party_api.enabled` 改 `true` 并填 `endpoint`、`api_key` 即可（字段映射在 `collectors/xhs.py` 里）。

### 3.4 渗透率锚点（可选）

`config.json` 里：

```json
"penetration": {
  "anchor_value": null,
  "anchor_date": null,
  "anchor_sov": null
}
```

例如你从财报查到「2026-06-30 中国内地累计注册会员 5,000 万人」，就填 `"anchor_value": 5000, "anchor_date": "2026-06-30"`，`anchor_sov` 留 `null` 让程序用当天的 SOV 自动代入。填完后看板会多显示一条"代理估算值"，但仍会标注不是真实渗透率。

**不填就保持 `null`**，只看「相对渗透指数」的趋势，这是最诚实的做法。

---

## 第 4 章 · 阶段三：部署到腾讯云（24 小时自动跑）〔已停用，见附录 A〕

> 本章及本章内所有命令、IP、端口、systemd 服务均已作废，仅保留作历史记录。
> 现行部署方式请直接看本文末尾的「附录 A · GitHub 无服务器部署」。

> 你已经开通腾讯云了。我们用**轻量应用服务器 Lighthouse**，最便宜的套餐就够（1核2G，具体价格以控制台实时显示为准）。

### 4.1 买一台服务器

1. 登录腾讯云控制台 → 搜索「轻量应用服务器」→ 「新建」；
2. 地域选离你近的（如北京/上海）；
3. **镜像选「Ubuntu 22.04 或 24.04」**（别选 Windows、别选 CentOS，本方案脚本是按 Ubuntu 写的）；
4. 套餐选最低配即可；
5. 设置 root 密码（记在小本子上），购买；
6. 在实例列表里记下 **公网 IP**（形如 `123.45.67.89`）。

### 4.2 上传代码

1. 把整个 `popmart-radar` 文件夹**压缩成 zip**（Mac：右键 → 压缩；Windows：右键 → 发送到压缩文件夹）。项目包我已经帮你打好了，直接上传那个 `.zip` 即可。
2. 在轻量服务器列表点「登录」，会打开一个网页版终端（OrcaTerm），**不用装任何软件**。
3. ⚠️ **先在终端粘一行 `cd ~` 并回车**，让提示符从 `:/opt$` 变成 `:~$`；然后再把 Mac 里的 `popmart-radar.zip` **直接拖进黑色终端窗口，松手**，等传输进度到 100%。
   （`/opt` 归 root 管，普通用户没有写权限，不先 `cd ~` 会提示「上传路径 /opt 无写权限」。）
   也可以点终端窗口**左上角的上传/下载图标**（鼠标悬停会弹出菜单）→「上传」→「本地上传」→ 选中 zip → 目标上传目录填 `/home/ubuntu`（或 `/tmp`），**别填 /opt** → 确定。
4. **先验证有没有传成功**，粘贴这一行，看有没有出现一行路径：

```bash
find /home /root /tmp /opt -maxdepth 4 -iname "*.zip" 2>/dev/null
```

> 看到类似 `/home/ubuntu/popmart-radar.zip` 才算成功；**什么都不显示 = 没传上去，回到第 3 步重拖一次**。

> ❗ **最常见的错误**：跳过上传直接粘部署命令，会看到
> `unzip: cannot find or open /home/ubuntu/popmart-radar.zip` 和一连串 `No such file or directory`。
> 这不是把服务器弄坏了，只是找不到压缩包；不用重装、不用重买，按下面重来一次即可。
>
> 若拖拽时提示「**上传路径 /opt 无写权限**」：先在终端粘 `cd ~` 回车，再重新拖一次（见第 3 步），或把上传目标目录改成 `/home/ubuntu`。

5. 粘贴「万能解压命令」（会自动找到压缩包，不管它在哪、叫什么名字）：

```bash
cd /opt
ZIP=$(find /home /root /tmp /opt -maxdepth 4 -type f -iname '*.zip' 2>/dev/null | head -n 1)
if [ -z "$ZIP" ]; then echo "❌ 没找到压缩包，请先拖进窗口上传"; else
echo "✅ 找到：$ZIP"
sudo rm -rf /opt/popmart-radar
sudo unzip -q -o "$ZIP" -d /opt
if [ ! -f /opt/popmart-radar/main.py ]; then sudo mv /opt/popmart-radar/popmart-radar/* /opt/popmart-radar/ 2>/dev/null; fi
sudo chown -R $(whoami) /opt/popmart-radar
cd /opt/popmart-radar && ls -lh main.py && echo "✅ 代码就位，可以继续 4.3 章"
fi
```

> 看到 `✅ 代码就位` 再往下走。解压后应该有 `/opt/popmart-radar/`，里面有 `main.py` 和 `config.json`。

### 4.3 改权限 + 一键配置环境

```bash
sudo chown -R $(whoami) /opt/popmart-radar
cd /opt/popmart-radar
sudo bash deploy/tencent_cloud_setup.sh
```

这个脚本会装 Python / cron、把服务器时区改成**北京时间**、用 **Python 自带的网页服务**（`popmart-web`，systemd 托管、开机自启、崩溃自动重启）把 `output/` 目录发布到 **8080 端口**。看到 `✓ 环境配置完成` 就算成功。

> 早期版本用过 nginx，但部分 Ubuntu 镜像上 nginx 的 IPv4/IPv6 双栈监听会抢同一个端口，导致服务反复起不来（报 `Address already in use`）。现已换成零依赖的 Python 静态服务，对本机实测三个报告文件都返回 200，效果完全一样。

接着一键安装程序（**这一步不要加 sudo**）：

```bash
bash scripts/install.sh
```

看到 `✓ 安装完成！` 即可。

#### 🆘 网页服务急救（终端出现 `nginx 状态: failed` 时用这一块）

nginx 起不来时不用再修它 —— 直接换成 Python 自带网页服务。确认顶部选中的是 **`Shell`**（不是 `Agent`），粘贴下面**一整块**，回车：

```bash
cd /opt/popmart-radar || exit 1
echo "=== 1 nginx 起不来的原因（留档，不用处理）==="
sudo tail -4 /var/log/nginx/error.log 2>/dev/null
echo "=== 2 停用 nginx、清空 8080 ==="
sudo systemctl stop nginx 2>/dev/null
sudo systemctl disable nginx 2>/dev/null
sudo fuser -k 8080/tcp 2>/dev/null
echo "=== 3 换成 Python 自带网页服务 ==="
sudo tee /etc/systemd/system/popmart-web.service >/dev/null <<'EOF'
[Unit]
Description=PopMart Radar Dashboard
After=network.target

[Service]
Type=simple
WorkingDirectory=/opt/popmart-radar/output
ExecStart=/usr/bin/python3 -m http.server 8080 --bind 0.0.0.0 --directory /opt/popmart-radar/output
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable popmart-web >/dev/null 2>&1
sudo systemctl restart popmart-web
sleep 1
echo "=== 4 验证 ==="
echo -n "网页服务: "; systemctl is-active popmart-web
echo -n "8080 监听: "; sudo ss -lntp | grep 8080 || echo "无"
echo -n "服务器自测: "; curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8080/dashboard.html
```

✅ 看到 `网页服务: active` 和 `服务器自测: 200` 就成了，接着做 4.4 放行端口。
❌ 若还是 `000`，把整段输出截图发给 WorkBuddy；也可以先看 `sudo journalctl -u popmart-web -n 20 --no-pager`。

> 这个服务开机自启、崩溃自动重启，以后**不用再管 nginx**。定时采集照旧由 cron 负责，两者互不干扰。

### 4.4 放行端口（很容易漏！）

腾讯云控制台 → 你的轻量服务器 → **「防火墙」** → 「添加规则」：

| 字段 | 填什么 |
|---|---|
| 应用类型 | 自定义 |
| 协议 | TCP |
| 端口 | `8080` |
| 来源 | 建议填**你自己的 IP**（更安全）；图省事填 `0.0.0.0/0` |

> 不放行这一步，浏览器一定打不开，这是最常见的"部署失败"原因。

### 4.5 打开看板

你的服务器公网 IP 是 `152.136.105.232`，下面三个地址可以**直接复制**到浏览器：

```
http://152.136.105.232:8080/dashboard.html
```

另外两个地址给 WorkBuddy 用（自动化提示词里已经写好了，不用你填）：

```
http://152.136.105.232:8080/report_latest.md
http://152.136.105.232:8080/data.json
```

> 如果换过服务器，把这三个地址和 `WORKBUDDY.md`、自动化提示词里的 IP 一起改掉。

### 4.6 设置每天自动跑

```bash
cd /opt/popmart-radar
bash scripts/setup_cron.sh
```

默认每天 **09:10 和 21:10（北京时间）** 各采集一次。看运行日志：

```bash
tail -f /opt/popmart-radar/logs/cron.log
```

（按 `Ctrl + C` 退出日志查看，不会关掉程序。）

想手动立刻跑一次：

```bash
cd /opt/popmart-radar && bash scripts/run.sh --live
```

### 4.7 安全建议

- 防火墙只放行你自己的 IP，别把整台服务器裸奔在公网；
- 如果买了第三方数据 API，**不要把 `api_key` 传到公开代码仓库**；
- 网页服务只暴露 `output/` 目录（三个报告文件），数据库和配置文件不会对外可见；别把别的文件放进 `output/`；
- 定期备份：`cp /opt/popmart-radar/data/radar.db ~/radar_backup_$(date +%F).db`

### 4.8 本章验收清单

- [ ] 控制台能看到服务器「运行中」，记下了公网 IP
- [ ] `sudo bash deploy/tencent_cloud_setup.sh` 显示 `✓ 环境配置完成`
- [ ] `systemctl is-active popmart-web` 显示 `active`（网页服务在跑）
- [ ] `bash scripts/install.sh` 显示 `✓ 安装完成！`
- [ ] 防火墙已添加 TCP 8080 规则
- [ ] 浏览器能打开 `http://公网IP:8080/dashboard.html`
- [ ] `bash scripts/setup_cron.sh` 打印出两条定时任务
- [ ] 第二天 `logs/cron.log` 里有新的运行记录

---

## 第 5 章 · 阶段四：接 WorkBuddy 自动化 Agent

### 5.1 分工

| 谁 | 干什么 |
|---|---|
| **腾讯云服务器** | 7×24 定时采集、算指标、生成看板和数据接口（不用你管） |
| **WorkBuddy 自动化** | 每天定时读 `data.json` / `report_latest.md`，写中文研判简报、提示异动、追踪观点、提醒你定期开投资委员会会议 |

### 5.2 最省事的做法：一句话让我帮你建好

把你的**公网 IP** 告诉我，然后对我说：

> 帮我建一个每天上午 9:30 的自动化任务：读取 `http://152.136.105.232:8080/data.json` 和 `http://152.136.105.232:8080/report_latest.md`，生成一份中文研判简报，重点看产品热度变化、SOV 异动和数据缺口，发现 7 日热度变化超过 30% 就重点提醒我。

我会直接把定时任务建好（默认先设为**暂停**，你确认后再启用），并且会按你现有的投资委员会流程，把"定期开会提醒"一起放进去。

> ✅ **这条自动化已建好并启用**：每天 09:30（北京时间），首次运行 2026-11-07 09:30。
> 接口不可达或当天数据未生成时只报「今日数据未就绪」，不会编造数字。
> 想暂停/改时间，对我说「暂停泡泡玛特日报自动化」或「把日报改到晚上 8 点」即可。

### 5.3 不部署腾讯云也能用（更简单的本机版）

如果你只想在本机跑：让 WorkBuddy 的自动化读本地文件即可，提示词改成读：

```
/你的项目路径/popmart-radar/output/report_latest.md
/你的项目路径/popmart-radar/output/data.json
```

完整的自动化提示词模板、异动阈值、每周复盘模板、以及和投资委员会的联动方式，都写在 **`WORKBUDDY.md`** 里，直接复制给我就行。

### 5.4 这个 Agent 能帮你判断什么（也说明不能判断什么）

✅ 能做：哪个 IP 热度在起来、哪个在退潮；联名/新品带来的声量峰值；关键词从"溢价/黄牛"转向"跌价/二手"这类叙事变化；数据缺口提醒（比如公众号阅读量还没补录）；把结论整理成投资委员会会前材料。

❌ 不能做：把声量直接当销量；把"渗透率代理指数"当真实渗透率；在缺少财报/调研锚点的情况下给出可用于估值模型的渗透率数字。

---

## 第 6 章 · 指标口径（讲人话版）

| 指标 | 怎么算的 | 该怎么理解 |
|---|---|---|
| **单篇原始互动分** | 播放×0.05 + 点赞×1 + 评论×3 + 收藏×2 + 分享×4 + 弹幕×0.5（权重在 `config.json` 可改） | 把不同互动折算成一个数，评论/分享比单纯播放更"有信息量" |
| **单篇热度** | `100 × ln(1+本篇互动分) ÷ ln(1+该平台近窗口最高互动分)` | **平台内**相对热度，用对数避免一条爆款把全部压平。B站和公众号不直接比大小 |
| **每日品牌热度** | 当天所有内容热度之和 | 同时反映"发文量"和"互动强度"，看趋势用 |
| **7 日动能** | 近 7 日热度 vs 前 7 日热度的变化百分比 | **红色=上升，绿色=下降**（按国内财经习惯，和 A股 一致） |
| **抽样声量份额 SOV** | 分母 = B站「品类关键词」搜索抽样全集；分子 = 其中提到品牌/旗下 IP 的内容，按互动分加权 | 只看 B站、只是抽样，**不是市场份额**。品牌词搜出来的内容只进热度、不进分母，避免份额虚高 |
| **相对渗透指数** | `100 × 当日 SOV ÷ 首日 SOV` | 只看趋势，首日=100 |
| **渗透率代理估算** | `外部锚点值 × 当日 SOV ÷ 锚点日 SOV` | **不是真实渗透率**，误差大，仅在你填了锚点后才出现 |

**已知局限**（看板底部也写了）：B站搜索最多返回约 1000 条、排序受平台算法影响、已做相关性过滤但仍可能有噪声；公众号/小红书数据依赖你导入的质量和频率；所有指标都是**相对趋势**，不等于销量、收入或市场份额。

---

## 第 7 章 · 日常使用与维护

| 我想… | 怎么做 |
|---|---|
| 每天看结果 | 什么都不用做，服务器上 cron 自动跑；浏览器刷新看板 |
| 立刻手动跑一次 | `cd /opt/popmart-radar && bash scripts/run.sh --live` |
| 检查程序是否健康 | `python3 main.py --validate` |
| 看数据库里有多少数据 | `python3 main.py --status` |
| 加新 IP / 改搜索词 | 改 `config.json` → `python3 main.py --validate` → `bash scripts/run.sh --live` |
| 补公众号阅读量 | 编辑 `data/manual/wechat_reads.csv` → 下次自动生效 |
| 补小红书笔记 | 追加到 `data/manual/xhs_notes.csv` → 下次自动生效 |
| 重新看演示效果 | `bash scripts/run.sh --demo`（**会清掉真实数据的展示**，再跑一次 `--live` 就恢复，历史真实数据不会丢） |
| 备份 | `cp data/radar.db ~/radar_backup_$(date +%F).db` |
| 取消定时任务 | `crontab -e`，删掉含 `popmart-radar` 的两行 |

> 小程序式提醒：`--demo` 只删演示数据、不会删真实历史数据；`--live` 只删演示数据、不会删真实历史数据。两边互不污染，放心切。

---

## 第 8 章 · 出问题了怎么办（对照表）

| 现象 | 原因 | 怎么修 |
|---|---|---|
| `python3: command not found` | 服务器没装 Python | `sudo apt install -y python3 python3-venv` |
| `Permission denied` | 文件没执行权限 / 目录属 root | `chmod +x scripts/*.sh main.py`；云端再执行 `sudo chown -R $(whoami) /opt/popmart-radar` |
| `config.json 格式错误` | 多写了逗号、注释或用了中文引号 | 撤回刚才改动；JSON 不允许注释，最后一项后不能有逗号；用 `python3 main.py --validate` 检查 |
| B站采集失败 / 返回 0 条 | 临时风控或网络波动 | 等 10 分钟重跑 `bash scripts/run.sh --live`；程序**不会**用假数据填补，会沿用数据库历史数据 |
| 看板数字全是 0 / 提示"没有任何可用于出报告的内容" | 数据库是空的 | 先 `bash scripts/run.sh --demo` 验证流程，再 `--live`；或按第 3 章补录数据 |
| 公众号阅读量全是 `—` | 没补录，正常 | 按 3.2 填 `wechat_reads.csv`；不补也能出关键词和产品热度 |
| 小红书 0 条 | CSV 只有表头 / 文件名不对 | 确认放在 `data/manual/xhs_notes.csv`，且至少有一行数据、列名对照 3.3 |
| 关键词里出现奇怪的词 | 未装 jieba 时的兜底词典法 | `pip3 install jieba` 后重跑；或把不想看到的词加进 `config.json` 的 `stopwords` |
| 8080 网页打不开 | **防火墙没放行**（最常见）/ 网页服务没起来 | 控制台加 TCP 8080 规则；服务器上 `sudo systemctl restart popmart-web`；`sudo journalctl -u popmart-web -n 20 --no-pager` 看日志 |
| 终端显示 `nginx 状态: failed` | 这台机器上 nginx 反复抢 8080 端口失败 | 不用修 nginx，直接用 4.3 章「网页服务急救」换成 Python 静态服务 |
| 定时任务没跑 | cron 没启动 / 服务器时区不对 | `sudo systemctl enable --now cron`；`sudo bash deploy/tencent_cloud_setup.sh` 会顺带设成北京时间；看 `logs/cron.log` |
| 网页中文乱码 | 文件被编辑器存成了非 UTF-8 | 用 VS Code 打开时选「UTF-8」重新保存；HTML 文件本身已带 UTF-8 声明 |
| 数字突然大幅跳变 | 采样窗口/词表改了，或某条爆款进入窗口 | 先看 `output/report_latest.md` 的"采集异常"和数据覆盖表，再判断是不是真异动 |
| 忘了跑到哪一步 | — | 重跑 `bash scripts/install.sh` 是安全的（不会删真实数据） |

还解决不了：把 `logs/run_日期.log` 或 `logs/cron.log` 最后 30 行发给 WorkBuddy，我照着报错给你改。

---

## 第 9 章 · 合规与免责

- 本程序只采集平台公开展示的内容与统计数据，不模拟登录、不绕过风控、不采集用户个人信息；
- 微信公众号文章阅读量、小红书浏览量在缺乏授权的情况下不可得，程序留空处理，请通过账号后台或合规数据服务商获取；
- 请遵守各平台用户协议与《数据安全法》《个人信息保护法》，控制调用频率，商业使用请确认数据授权；
- 所有指标为自定义合成指标，**仅供研究参考，不构成任何投资建议**；
- 演示数据为程序生成，已醒目标注，**禁止用于任何投资判断**。

---

## 附：命令速查卡

```bash
# 本机（Mac）
cd ~/WorkBuddy/2026-11-05-16-35-19/popmart-radar
bash scripts/install.sh                    # 首次：安装 + 体检 + 演示
python3 main.py --validate                 # 体检（含 B站接口连通性）
python3 main.py --status                   # 看数据量
python3 scripts/history_sync.py --status    # 看历史快照 / 数据库条数
bash scripts/run.sh --live                 # 只在本机跑一次真实采集（不推送）
bash scripts/publish_local.sh              # 采集 + 门禁 + 导出 + 推送（境内网络兜底）
open output/dashboard.html                # 打开看板

# 线上（GitHub，日常不用敲命令）
# 仓库 Actions 页 -> 泡泡玛特雷达 · 采集与发布 -> Run workflow  手动补跑
# 仓库 Settings -> Pages -> Source 选 gh-pages / (root)          启用在线看板（只做一次）
```

---

## 附录 A · GitHub 无服务器部署（2026-12-07 起，现行架构）

### A.1 一句话

服务器没了，就把 git 仓库当服务器用：**GitHub Actions 负责定时和计算，仓库负责存历史与产出，
raw / Pages 负责对外发布**。全程不需要公网 IP、端口、防火墙、systemd、cron，也不需要任何 API Key。

| 层 | 旧（腾讯云） | 新（GitHub） |
|---|---|---|
| 定时 | 服务器 cron 09:10 / 21:10 | `.github/workflows/collect.yml` 的 `schedule`（UTC 01:10 / 13:10） |
| 计算 | 服务器上的 `main.py` | 同一个 `main.py`，Actions 的 ubuntu runner 直接跑（核心零第三方依赖） |
| 存储 | 服务器本地 `data/radar.db` | 仓库内 `data/history.jsonl` 文本快照，跑前 restore、跑后 export |
| 发布 | `python -m http.server :8080` | `raw.githubusercontent.com`（数据）+ GitHub Pages（看板） |
| 凭据 | 服务器 SSH、防火墙规则 | 只需 Actions 自带的 `GITHUB_TOKEN` |

### A.2 新增 / 改动了哪些文件

| 文件 | 作用 |
|---|---|
| `.github/workflows/collect.yml` | 定时采集与发布流水线；支持 `workflow_dispatch` 手动补跑 |
| `core/clock.py` | 统一北京时间；替换所有模块的 `datetime.now()` |
| `scripts/history_sync.py` | SQLite ↔ `data/history.jsonl` 历史快照（restore / export / status） |
| `scripts/check_output.py` | 发布前门禁：本次没真实采到，就不提交、不刷新 `generated_at` |
| `scripts/publish_local.sh` | 本机一键补采并推送，走境内网络绕开 B站风控 |
| `WORKBUDDY.md` | 自动化提示词里的两个地址已换成 raw URL |
| `deploy/tencent_cloud_setup.sh`、`scripts/setup_cron.sh` | 头部标注停用，仅作归档 |

### A.3 一次任务跑起来会发生什么

1. `checkout` 拉代码 → `setup-python` 准备 Python 3.12；
2. `history_sync.py --restore`：把仓库里的 `data/history.jsonl` 回灌成 SQLite，恢复 60 天窗口；
3. `main.py --validate`：体检，含真实发一次 B站请求（失败不阻断）；
4. `main.py --live`：真实采集 → 计算 → 生成 `output/dashboard.html`、`report_latest.md`、`data.json`；
5. `check_output.py`：**门禁**。检查 `mode=live`、`generated_at` 是北京时间当天、
   本次 B站确实采到内容、无致命错误；任一不满足就中止发布；
6. `history_sync.py --export`：把合并后的内容导出回文本快照；
7. `git commit && git push`：提交 `output/` 与 `data/history.jsonl`；
8. 把 `output/` 发到 `gh-pages` 分支供 Pages 使用；
9. 无论成功失败，上传 `logs/` 作为运行日志产物。

### A.4 三个必须解决的坑

**坑一：时区。** Actions 的 runner 是 UTC，直接 `datetime.now()` 会让 `generated_at` 慢 8 小时，
下游自动化按「是否为当天」做前置检查时会误判。解法是 `core/clock.py` 显式 UTC+8，
配合 workflow 的 `TZ: Asia/Shanghai` 与 cron 的 UTC 换算，三重保证。

**坑二：SQLite 不跨次保留。** Actions 每次都是全新机器，本地 `.db` 会消失，
60 日趋势和 7 日动能会天天归零。解法是把 posts 表导成按 id 排序、每行一条的
`data/history.jsonl`（纯文本、git diff 友好、可审计），随仓库提交；演示数据一律不进快照，
导出 0 条时拒绝覆盖已有非空快照，防止一次空跑抹掉全部历史。

**坑三：境外出口 IP 与「假完成」。** Actions 的出口在境外，B站搜索接口偶发风控返回 0 条。
更隐蔽的问题是：即便本次 0 条，程序仍会用数据库里的历史内容重新生成一份报告，
并把 `generated_at` 刷成今天 —— 看起来像今日数据，其实是历史数据。
门禁通过**采集日志里的「B站合计去重 N 条」**判断本次是否真的采到（而不是看历史累计条数），
不通过就不提交，公开地址保留上一期；下游自动化读到旧日期，按既定规则报「今日数据未就绪」。
需要补跑时，Actions 点 `Run workflow`，或本机 `bash scripts/publish_local.sh` 走境内网络。

### A.5 首次启用清单

1. 仓库已建好并推送了全部文件（含 `.github/workflows/collect.yml`）；
2. 进仓库 **Actions 页**，确认 `泡泡玛特雷达 · 采集与发布` 已出现且未被禁用；
3. 点一次 **Run workflow** 手动跑，等它变绿；去 raw 地址确认 `generated_at` 是北京时间当天；
4. **（可选）** 仓库 **Settings → Pages → Build and deployment → Source** 选
   `Deploy from a branch` → Branch `gh-pages` / `(root)` → Save，之后可在线看看板；
5. 把 WorkBuddy 每日自动化提示词里的两个地址换成**本文顶部公告表格**里的 raw URL，
   并把触发时间调到 **09:40 之后**（避开采集排队与 CDN 缓存）；
   直接对 WorkBuddy 说一句「把泡泡玛特日报自动化的地址改成 GitHub 新地址」即可；
6. 想改采集关键词，只改 `config.json` 并提交，workflow 会因 `config.json` 变更自动跑一次。

### A.6 日常运维

| 情况 | 动作 |
|---|---|
| 看今天有没有采到 | 仓库 Actions 页看当次运行结果；或打开 raw 的 `data.json` 看 `generated_at` |
| 当天采集失败 | Actions 页 `Run workflow` 手动重跑；或本机 `bash scripts/publish_local.sh` |
| 读到旧内容 | raw CDN 缓存，URL 末尾加 `?ts=<当前 Unix 时间戳>` 破缓存 |
| 改品牌词 / 品类词 / 权重 | 改 `config.json` 并提交，自动触发一次采集 |
| 补录公众号阅读量、小红书笔记 | 照第 3 章写入 `data/manual/*.csv` 并提交，下次采集自动纳入 |
| 看历史序列 | `git log -- output/data.json`，或读 `data/history.jsonl` |

### A.7 已知限制（如实说明，不要当成 bug 乱修）

- GitHub Actions 的 `schedule` **不保证准点**，高峰时段可能排队延后，极端情况下会跳过；
  所以自动化触发时间要留缓冲，且仍保留 `generated_at` 当天校验。
- GitHub 对**连续 60 天无任何活动**的仓库会自动停用定时工作流；若发现任务消失，
  去 Actions 页重新启用或手动跑一次即可。
- `raw.githubusercontent.com` 有短时 CDN 缓存，推送后可能几分钟内仍是旧内容。
- B站对境外 IP 可能风控，导致某次采集 0 条；此时依赖门禁 + 手动补跑，不用假数据填补。
- 原服务器上的 60 天真实历史库**已不可恢复**；新序列从首次成功采集起算，
  7 日动能需要至少 14 天数据才完整，**禁止用旧简报里的数字回填**。
- 公开仓库的 GitHub-hosted runner 与 Pages 按 GitHub 现行免费政策使用，具体以账户账单页为准。

### A.8 数据铁律（迁移后不变）

- 所有结论只能引用产出文件里真实存在的数字，禁止推算、补全、臆造；
- 「抽样声量份额 SOV」不等于真实品牌渗透率，相对渗透指数**不能**用于估值或买卖建议；
- 公众号阅读量、小红书浏览量缺失时写「未获得」，绝不写 0；
- `errors` 非空时逐条列出，并明确程序没有用假数据填补；
- `mode=demo` 时一律标注「模拟数据，不可用于决策」；
- 本简报基于公开社媒抽样数据，仅供研究参考，不构成投资建议。
