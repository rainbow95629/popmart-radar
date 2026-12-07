"""报告生成：自包含 HTML 看板（离线双击即可看）+ Markdown 简报 + data.json。

HTML 里的图表是内联 SVG，不依赖任何 CDN / JS 库，服务器断网也能正常显示。
"""
import html
import json
import os
from core.clock import now_bj_str

COLORS = ["#2563eb", "#dc2626", "#16a34a", "#7c3aed", "#ea580c", "#0891b2"]
UP_RED = "#dc2626"     # 涨/上升用红（A 股及国内财经惯例）
DOWN_GREEN = "#16a34a"  # 跌/下降用绿

CSS = """
:root{--bg:#f5f7fa;--card:#ffffff;--line:#e6e9ef;--text:#1f2937;--muted:#6b7280;--blue:#2563eb;}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);
 font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",Arial,sans-serif;
 font-size:14px;line-height:1.6}
.wrap{max-width:1180px;margin:0 auto;padding:24px 20px 60px}
h1{font-size:26px;margin:0 0 6px}h2{font-size:18px;margin:0 0 16px;padding-left:10px;border-left:4px solid var(--blue)}
.sub{color:var(--muted);font-size:13px;margin-bottom:18px}
.badge{display:inline-block;padding:2px 10px;border-radius:20px;font-size:12px;font-weight:600;vertical-align:middle}
.badge.demo{background:#fee2e2;color:#b91c1c}.badge.live{background:#dcfce7;color:#15803d}
.warn{background:#fffbeb;border:1px solid #fde68a;color:#92400e;padding:14px 16px;border-radius:10px;margin-bottom:20px;font-size:13px}
.warn b{color:#78350f}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:14px;margin-bottom:22px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px 18px;box-shadow:0 1px 2px rgba(0,0,0,.03)}
.card .label{color:var(--muted);font-size:12px}.card .value{font-size:26px;font-weight:700;margin-top:6px;line-height:1.2}
.card .hint{color:var(--muted);font-size:11px;margin-top:6px}
.panel{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:20px;margin-bottom:20px;box-shadow:0 1px 2px rgba(0,0,0,.03)}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:20px}
@media(max-width:900px){.grid2{grid-template-columns:1fr}}
.barrow{display:flex;align-items:center;gap:10px;margin-bottom:9px;font-size:13px}
.barname{width:150px;flex:none;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bartrack{flex:1;background:#f1f3f7;border-radius:6px;height:16px;overflow:hidden}
.barfill{height:100%;background:linear-gradient(90deg,#3b82f6,#2563eb);border-radius:6px}
.barval{width:88px;text-align:right;color:var(--muted);font-variant-numeric:tabular-nums}
.tag{display:inline-block;background:#eff6ff;color:#1d4ed8;border:1px solid #dbeafe;border-radius:16px;padding:3px 11px;margin:3px 5px 3px 0;font-size:12px}
.tag .n{color:#64748b;font-size:11px;margin-left:4px}
table{width:100%;border-collapse:collapse;font-size:12.5px}
th{background:#f8fafc;text-align:left;padding:9px 8px;border-bottom:1px solid var(--line);color:var(--muted);font-weight:600;white-space:nowrap}
td{padding:9px 8px;border-bottom:1px solid #f1f3f7;vertical-align:top}
td.title{max-width:420px;word-break:break-all}a{color:var(--blue);text-decoration:none}a:hover{text-decoration:underline}
.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.muted{color:var(--muted)}.small{font-size:12px}
.foot{color:var(--muted);font-size:12px;line-height:1.9;border-top:1px solid var(--line);padding-top:18px;margin-top:26px}
.legend{display:flex;gap:16px;flex-wrap:wrap;font-size:12px;color:var(--muted);margin-top:8px}
.legend i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:5px}
"""


def esc(s):
    return html.escape(str(s if s is not None else ""), quote=True)


def fmt(v, digits=0):
    if v is None:
        return "—"
    if isinstance(v, (int, float)):
        if abs(v) >= 10000:
            return "{:,.1f}万".format(v / 10000)
        return ("{:,.%df}" % digits).format(v)
    return str(v)


def smooth(vals, w=3):
    out = []
    for i in range(len(vals)):
        chunk = vals[max(0, i - w + 1):i + 1]
        out.append(sum(chunk) / len(chunk))
    return out


def svg_multiline(days, lines, height=250, ytitle=""):
    """lines = [{'name':..., 'values':[...], 'color':...}]，值可为 None。"""
    W, H = 920, height
    pl, pr, pt, pb = 52, 18, 18, 30
    iw, ih = W - pl - pr, H - pt - pb
    allv = [v for ln in lines for v in ln["values"] if v is not None and v >= 0]
    ymax = max(allv) if allv else 1
    ymax = ymax * 1.15 if ymax > 0 else 1
    n = max(len(days), 1)

    def x(i):
        return pl + (iw * i / max(n - 1, 1))

    def y(v):
        return pt + ih - (ih * min(v, ymax) / ymax)

    parts = ['<svg viewBox="0 0 %d %d" width="100%%" height="%d" '
             'preserveAspectRatio="xMidYMid meet" role="img">' % (W, H, H)]
    for k in range(5):
        gy = pt + ih * k / 4
        val = ymax * (1 - k / 4)
        parts.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="#eef1f6" stroke-width="1"/>'
                     % (pl, gy, W - pr, gy))
        parts.append('<text x="%d" y="%.1f" font-size="10" fill="#9ca3af" text-anchor="end">%s</text>'
                     % (pl - 6, gy + 3, esc(fmt(val, 0))))
    for idx in sorted(set([0, n // 3, n * 2 // 3, n - 1])):
        if 0 <= idx < n:
            parts.append('<text x="%.1f" y="%d" font-size="10" fill="#9ca3af" text-anchor="middle">%s</text>'
                         % (x(idx), H - 8, esc(str(days[idx])[5:])))
    for li, ln in enumerate(lines):
        pts = [(x(i), y(v)) for i, v in enumerate(ln["values"]) if v is not None]
        if len(pts) < 2:
            continue
        d = " ".join("%.1f,%.1f" % p for p in pts)
        if li == 0:
            area = "%.1f,%.1f " % (pts[0][0], pt + ih) + d + " %.1f,%.1f" % (pts[-1][0], pt + ih)
            parts.append('<polygon points="%s" fill="%s" opacity="0.08"/>' % (area, ln["color"]))
        parts.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="2.2" '
                     'stroke-linejoin="round" stroke-linecap="round"/>' % (d, ln["color"]))
        lx, ly = pts[-1]
        parts.append('<circle cx="%.1f" cy="%.1f" r="3.5" fill="%s"/>' % (lx, ly, ln["color"]))
    if ytitle:
        parts.append('<text x="%d" y="12" font-size="10" fill="#9ca3af">%s</text>' % (pl, esc(ytitle)))
    parts.append("</svg>")
    legend = '<div class="legend">' + "".join(
        '<span><i style="background:%s"></i>%s</span>' % (ln["color"], esc(ln["name"]))
        for ln in lines) + "</div>"
    return "".join(parts) + legend


def bar_rows(items, value_key="heat", label_key="name", suffix=""):
    if not items:
        return '<p class="muted">暂无数据</p>'
    top = items[:10]
    mx = max([it[value_key] for it in top]) or 1
    out = []
    for it in top:
        pct = max(2, 100 * it[value_key] / mx)
        out.append(
            '<div class="barrow"><div class="barname" title="%s">%s</div>'
            '<div class="bartrack"><div class="barfill" style="width:%.1f%%"></div></div>'
            '<div class="barval">%s%s</div></div>'
            % (esc(it[label_key]), esc(it[label_key]), pct, fmt(it[value_key], 0), suffix)
        )
    return "".join(out)


def build_html(m, mode, notes, errors, config):
    is_demo = mode == "demo"
    t = m["totals"]
    sov = m["sov"]["overall"]
    pen = m["penetration"]
    pen_points = [p["index"] for p in pen["series"] if p["index"] is not None]
    pen_last = pen_points[-1] if pen_points else None

    heat_vals = [d["heat"] for d in m["daily_series"]]
    recent30 = m["daily_series"][-30:] if len(m["daily_series"]) >= 30 else m["daily_series"]
    days30 = [d["day"] for d in recent30]
    main_lines = [{"name": "每日品牌热度", "values": [d["heat"] for d in recent30], "color": COLORS[0]}]

    prod_lines = []
    for i, p in enumerate(m["products"][:4]):
        prod_lines.append({"name": p["name"], "values": smooth(p["series"][-30:], 3)
                           if len(p["series"]) >= 30 else smooth(p["series"], 3),
                           "color": COLORS[i % len(COLORS)]})

    # SOV 序列
    sov_lines = [{"name": "抽样声量份额 SOV (%)",
                  "values": [m["sov"]["daily"].get(d) for d in days30], "color": COLORS[1]}]
    pen_lines = [{"name": "相对渗透指数（首日=100）",
                  "values": [p["index"] for p in pen["series"][-30:]], "color": COLORS[3]}]

    momentum = m["momentum_7d_pct"]
    mom_color = UP_RED if (momentum or 0) >= 0 else DOWN_GREEN
    mom_text = ("+" if (momentum or 0) >= 0 else "") + (fmt(momentum, 1) + "%" if momentum is not None else "—")

    H = []
    H.append('<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">')
    H.append('<meta name="viewport" content="width=device-width,initial-scale=1">')
    H.append('<title>泡泡玛特社媒热度雷达</title><style>%s</style></head><body><div class="wrap">' % CSS)
    H.append('<h1>%s · 社媒热度雷达 <span class="badge %s">%s</span></h1>'
             % (esc(config.get("brand", "泡泡玛特")),
                "demo" if is_demo else "live",
                "演示数据 / 请勿用于决策" if is_demo else "真实采集"))
    H.append('<div class="sub">生成时间 %s ｜ 统计窗口 %d 天 ｜ 数据源：B站公开接口 + 公众号/小红书合规导入</div>'
             % (esc(m["generated_at"]), len(m["days"])))

    if is_demo:
        H.append('<div class="warn"><b>⚠️ 当前展示的是模拟演示数据</b>，仅用于验证程序能跑通，'
                 '所有数字都是生成的，<b>禁止用于任何投资判断</b>。'
                 '运行 <code>python3 main.py --live</code> 会自动清除演示数据并切换到真实采集。</div>')
    H.append('<div class="warn"><b>数据口径必读：</b>'
             '① <b>B站</b>的播放/点赞/评论/收藏为公开接口真实数据（搜索抽样，非全量）；'
             '② <b>微信公众号</b>不向第三方开放竞品阅读量，阅读量只能来自你人工补录或已购买的合规数据服务，缺失即留空；'
             '③ <b>小红书</b>公开页面不显示浏览量，只有点赞/收藏/评论，缺失即留空；'
             '④ 下方「渗透率」是<b>声量代理指数，不是真实品牌渗透率</b>，不能用于估值模型。</div>')

    if errors:
        H.append('<div class="warn"><b>本次采集有 %d 条提示/错误：</b><br>%s</div>'
                 % (len(errors), "<br>".join(esc(e) for e in errors[:8])))

    H.append('<div class="cards">')
    cards = [
        ("内容总数", fmt(t["posts"]), "窗口内去重内容数"),
        ("近 7 日热度", fmt(sum(heat_vals[-7:]), 0), "平台内归一化热度之和"),
        ("7 日动能", '<span style="color:%s">%s</span>' % (mom_color, mom_text), "近7日 vs 前7日（红涨绿跌）"),
        ("抽样声量份额 SOV", (fmt(sov, 1) + "%") if sov is not None else "—",
         "仅 B站品类词抽样｜分母 %d 条 / 分子 %d 条" %
         (m["sov"]["universe_posts"], m["sov"]["brand_posts"])),
        ("相对渗透指数", fmt(pen_last, 1) if pen_last is not None else "—",
         "首日=100" + ("｜已用外部锚点校准" if pen["calibrated"] else "｜未校准，仅趋势")),
    ]
    for label, value, hint in cards:
        H.append('<div class="card"><div class="label">%s</div><div class="value">%s</div>'
                 '<div class="hint">%s</div></div>' % (label, value, hint))
    H.append('</div>')

    H.append('<div class="panel"><h2>每日品牌热度趋势（近 30 天）</h2>%s'
             '<p class="muted small">热度 = Σ 每条内容的平台内归一化热度（对数缩放），同时反映发文量与互动强度。'
             '跨平台量纲已分别归一化，不等于简单播放量相加。</p></div>'
             % svg_multiline(days30, main_lines, 240, "热度"))

    H.append('<div class="grid2">')
    H.append('<div class="panel"><h2>产品 / IP 热度榜</h2>%s'
             '<p class="muted small">按命中产品别名的内容热度加总，一条内容可归入多个 IP。</p></div>'
             % bar_rows(m["products"]))
    H.append('<div class="panel"><h2>主题词频 Top 20</h2>%s</div>' %
             ("".join('<span class="tag">%s<span class="n">×%d</span></span>' % (esc(k), v)
                      for k, v in m["topics"][:20]) or '<p class="muted">暂无数据</p>'))
    H.append('</div>')

    H.append('<div class="panel"><h2>头部 IP 热度走势（3 日滑动平均，近 30 天）</h2>%s</div>'
             % svg_multiline(days30, prod_lines, 230, "热度"))

    H.append('<div class="grid2">')
    H.append('<div class="panel"><h2>抽样声量份额 SOV（近 30 天）</h2>%s'
             '<p class="muted small">分母＝B站「品类关键词」搜索抽样全集；分子＝其中提及品牌/旗下 IP 的内容互动量。'
             '品牌词搜索结果只计入热度、不进分母，避免份额被系统性抬高。搜索结果有上限，属抽样口径，不是市场份额。</p></div>'
             % svg_multiline(days30, sov_lines, 200, "%"))
    H.append('<div class="panel"><h2>渗透率代理指数（近 30 天）</h2>%s'
             '<p class="muted small">%s</p></div>'
             % (svg_multiline(days30, pen_lines, 200, "指数"), esc(pen["disclaimer"])))
    H.append('</div>')

    H.append('<div class="grid2">')
    H.append('<div class="panel"><h2>高频关键词 Top 25</h2>%s</div>' %
             ("".join('<span class="tag">%s<span class="n">×%d</span></span>' % (esc(k), v)
                      for k, v in m["keywords"][:25]) or '<p class="muted">暂无数据</p>'))
    cov = ['<table><tr><th>平台</th><th class="num">内容数</th><th class="num">有播放/阅读</th>'
           '<th class="num">有互动数</th><th class="num">热度</th></tr>']
    for c in m["coverage"]:
        cov.append('<tr><td>%s</td><td class="num">%d</td><td class="num">%d</td>'
                   '<td class="num">%d</td><td class="num">%s</td></tr>'
                   % (esc(c["platform"]), c["posts"], c["with_views"], c["with_likes"], fmt(c["heat"], 0)))
    cov.append("</table>")
    H.append('<div class="panel"><h2>平台数据覆盖度</h2>%s'
             '<p class="muted small">「有播放/阅读」为空属正常：公众号阅读量与小红书浏览量不公开。</p></div>'
             % "".join(cov))
    H.append('</div>')

    rows = ['<table><tr><th>日期</th><th>平台</th><th>标题</th><th>命中 IP</th>'
            '<th class="num">播放/阅读</th><th class="num">点赞</th><th class="num">热度</th></tr>']
    for p in m["top_posts"][:25]:
        title_cell = ('<a href="%s" target="_blank">%s</a>' % (esc(p["url"]), esc(p["title"]))
                      if p.get("url") else esc(p["title"]))
        rows.append('<tr><td class="muted">%s</td><td>%s</td><td class="title">%s</td>'
                    '<td class="small">%s</td><td class="num">%s</td><td class="num">%s</td>'
                    '<td class="num">%s</td></tr>'
                    % (esc(p.get("published_at")), esc({"bilibili": "B站", "wechat": "公众号",
                                                        "xiaohongshu": "小红书"}.get(p["platform"], p["platform"])),
                       title_cell, esc("、".join(p.get("products") or []) or "—"),
                       fmt(p.get("views")), fmt(p.get("likes")), fmt(p.get("heat"), 1)))
    rows.append("</table>")
    H.append('<div class="panel"><h2>热度最高的内容 Top 25</h2>%s</div>' % "".join(rows))

    H.append('<div class="foot"><b>口径与免责说明</b><br>'
             '1. 热度指标为本项目自定义合成指标，用于观察「相对变化趋势」，不等于销量、收入或市场份额。<br>'
             '2. SOV 基于 B站品类关键词搜索抽样（每词默认 2 页），平台最多返回约 1000 条，存在抽样偏差；'
             '搜索结果已做相关性过滤，但仍可能含噪声。<br>'
             '3. 公众号阅读量、小红书浏览量在不接入合规数据服务时为空，程序不以 0 或估算值填充。<br>'
             '4. 「品牌渗透率」在营销学上指目标人群中曾购买/使用过品牌的比例，需消费者调研或会员数据才能测算；'
             '本看板只提供按声量份额外推的代理指数，误差可能很大。<br>'
             '5. 本项目仅采集平台公开展示数据，遵守调用频率限制，不采集个人信息、不绕过平台风控；'
             '如用于商业用途，请自行确认已获得相应数据授权。<br>'
             '6. 所有内容仅供研究参考，<b>不构成任何投资建议</b>。<br><br>'
             '<b>本次采集日志：</b><br>%s</div>'
             % ("<br>".join(esc(n) for n in (notes + errors)[:20]) or "无"))
    H.append('</div></body></html>')
    return "".join(H)


def build_markdown(m, mode, notes, errors, config):
    L = []
    L.append("# %s 社媒热度雷达 · 每日简报" % config.get("brand", "泡泡玛特"))
    L.append("")
    L.append("- 生成时间：%s" % m["generated_at"])
    L.append("- 数据模式：**%s**%s" % (mode, "（⚠️ 模拟数据，禁止用于投资判断）" if mode == "demo" else "（真实采集）"))
    L.append("- 统计窗口：%d 天；去重内容：%d 条" % (len(m["days"]), m["totals"]["posts"]))
    L.append("")
    L.append("## 一、核心数字")
    L.append("")
    L.append("| 指标 | 数值 | 口径 |")
    L.append("|---|---|---|")
    L.append("| 近 7 日热度 | %s | 平台内归一化后求和 |" % fmt(sum(d["heat"] for d in m["daily_series"][-7:]), 0))
    L.append("| 7 日动能 | %s | 近7日 vs 前7日 |" %
             (("%+.1f%%" % m["momentum_7d_pct"]) if m["momentum_7d_pct"] is not None else "—"))
    L.append("| 抽样声量份额 SOV | %s | 仅 B站 抽样口径 |" %
             (("%.2f%%" % m["sov"]["overall"]) if m["sov"]["overall"] is not None else "—"))
    pidx = [p["index"] for p in m["penetration"]["series"] if p["index"] is not None]
    L.append("| 相对渗透指数 | %s | 首日=100，%s |" %
             (fmt(pidx[-1], 1) if pidx else "—",
              "已用外部锚点校准" if m["penetration"]["calibrated"] else "**未校准，仅趋势**"))
    L.append("")
    L.append("## 二、产品 / IP 热度 Top 8")
    L.append("")
    L.append("| 排名 | IP | 内容数 | 热度 | 互动加权 |")
    L.append("|---|---|---|---|---|")
    for i, p in enumerate(m["products"][:8], 1):
        L.append("| %d | %s | %d | %s | %s |" % (i, p["name"], p["posts"],
                                                fmt(p["heat"], 0), fmt(p["engagement"], 0)))
    L.append("")
    L.append("## 三、主题与关键词")
    L.append("")
    L.append("- 高频主题：%s" % ("、".join("%s(%d)" % (k, v) for k, v in m["topics"][:10]) or "无"))
    L.append("- 高频词：%s" % ("、".join("%s(%d)" % (k, v) for k, v in m["keywords"][:15]) or "无"))
    L.append("")
    L.append("## 四、数据覆盖与缺口")
    L.append("")
    L.append("| 平台 | 内容数 | 有播放/阅读 | 有互动 |")
    L.append("|---|---|---|---|")
    for c in m["coverage"]:
        L.append("| %s | %d | %d | %d |" % (c["platform"], c["posts"], c["with_views"], c["with_likes"]))
    L.append("")
    L.append("> 公众号阅读量与小红书浏览量不向第三方公开，缺失属正常，程序不填充 0 或估算值。")
    L.append("> 社媒声量无法直接推算真实品牌渗透率；当前渗透率数字仅为声量份额代理指数，"
             "如需可用于估值模型的口径，必须补充消费者调研或财报会员数据做锚点校准。")
    L.append("")
    if errors:
        L.append("## 五、采集异常（需关注）")
        L.append("")
        for e in errors[:10]:
            L.append("- %s" % e)
        L.append("")
    L.append("---")
    L.append("")
    L.append("*本简报由 popmart-radar 自动生成，仅供研究参考，不构成投资建议。*")
    return "\n".join(L) + "\n"


def write_all(root, m, mode, notes, errors, config):
    outdir = os.path.join(root, "output")
    os.makedirs(outdir, exist_ok=True)
    html_path = os.path.join(outdir, "dashboard.html")
    md_path = os.path.join(outdir, "report_latest.md")
    json_path = os.path.join(outdir, "data.json")

    with open(html_path, "w", encoding="utf-8") as f:
        f.write(build_html(m, mode, notes, errors, config))
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(build_markdown(m, mode, notes, errors, config))

    slim = dict(m)
    slim["top_posts"] = [
        {k: p.get(k) for k in ("platform", "published_at", "title", "url", "views",
                               "likes", "comments", "collects", "shares", "heat",
                               "products", "keywords", "metric_note")}
        for p in m["top_posts"]
    ]
    payload = {
        "mode": mode,
        "generated_at": now_bj_str(),
        "brand": config.get("brand"),
        "notes": notes,
        "errors": errors,
        "metrics": slim,
    }
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return {"dashboard": html_path, "markdown": md_path, "json": json_path}
