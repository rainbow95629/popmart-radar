"""指标计算：内容热度、产品热度、声量份额(SOV)、渗透率代理指数。

口径（重要，避免误读）：
1) 每条内容的 raw_score = 各互动字段 × 权重求和。不同平台量纲不同，禁止直接跨平台相加比较。
2) heat = 100 × ln(1+raw_score) / ln(1+该平台近窗口最大 raw_score)，是「平台内相对热度」。
3) 每日品牌热度 = 当日所有内容 heat 之和 × 平台权重，反映「声量 + 互动强度」。
4) SOV 只用 B 站「品类关键词」的抽样结果计算：分母=品类词抽样全集，分子=其中提及
   品牌/旗下 IP 的内容。品牌词搜索结果只用于算热度，不进 SOV 分母（否则份额会被高估）。
   这是「抽样声量份额」，不是全平台真实声量份额，更不是市场份额。
5) 渗透率：社媒数据无法直接推算真实渗透率。默认只给「相对渗透指数」；
   只有用户填入外部锚点（财报/调研）时才给线性外推的代理估算，并强制标注误差。
"""
import math
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

from core.clock import now_bj_str

PLATFORM_LABELS = {
    "bilibili": "B站",
    "wechat": "微信公众号",
    "xiaohongshu": "小红书",
}


def raw_score(post, weights):
    total = 0.0
    for key, w in weights.items():
        v = post.get(key)
        if v is None:
            continue
        try:
            total += float(v) * float(w)
        except (TypeError, ValueError):
            continue
    return round(total, 2)


def _day_range(days):
    end = date.today()
    return [(end - timedelta(days=i)).isoformat() for i in range(days - 1, -1, -1)]


def compute(posts, config, days=None):
    days = days or int(config.get("lookback_days", 60))
    weights = config.get("weights", {})
    pweights = config.get("platform_weights", {})
    all_days = _day_range(days)

    # 1. 逐条打分 + 平台内归一化
    max_by_platform = defaultdict(float)
    scored = []
    for p in posts:
        q = dict(p)
        q["raw_score"] = raw_score(q, weights)
        scored.append(q)
        max_by_platform[q.get("platform")] = max(max_by_platform[q.get("platform")], q["raw_score"])
    for q in scored:
        ceiling = max_by_platform.get(q.get("platform"), 0.0)
        q["heat"] = round(100.0 * math.log1p(max(q["raw_score"], 0.0)) /
                          math.log1p(max(ceiling, 1.0)), 2) if ceiling > 0 else 0.0
        q["heat"] = round(q["heat"] * float(pweights.get(q.get("platform"), 1.0)), 2)

    # 2. 每日序列
    daily = {d: {"posts": 0, "heat": 0.0, "engagement": 0.0} for d in all_days}
    by_platform_daily = defaultdict(lambda: defaultdict(float))
    for q in scored:
        d = (q.get("published_at") or "")[:10]
        if d not in daily:
            continue
        daily[d]["posts"] += 1
        daily[d]["heat"] += q["heat"]
        daily[d]["engagement"] += q["raw_score"]
        by_platform_daily[q.get("platform")][d] += q["heat"]
    for d in daily:
        daily[d]["heat"] = round(daily[d]["heat"], 2)
        daily[d]["engagement"] = round(daily[d]["engagement"], 2)

    daily_series = [
        {"day": d, "posts": daily[d]["posts"], "heat": daily[d]["heat"],
         "engagement": daily[d]["engagement"],
         "platform_heat": {k: round(by_platform_daily[k].get(d, 0.0), 2)
                           for k in PLATFORM_LABELS}}
        for d in all_days
    ]

    # 3. 产品榜 + 产品每日趋势
    product_map = defaultdict(lambda: {"posts": 0, "heat": 0.0, "engagement": 0.0,
                                       "by_platform": defaultdict(int), "days": defaultdict(float)})
    for q in scored:
        for prod in q.get("products") or []:
            e = product_map[prod]
            e["posts"] += 1
            e["heat"] += q["heat"]
            e["engagement"] += q["raw_score"]
            e["by_platform"][q.get("platform")] += 1
            d = (q.get("published_at") or "")[:10]
            if d in daily:
                e["days"][d] += q["heat"]
    products = []
    for name, e in product_map.items():
        products.append({
            "name": name,
            "posts": e["posts"],
            "heat": round(e["heat"], 2),
            "engagement": round(e["engagement"], 2),
            "by_platform": {PLATFORM_LABELS.get(k, k): v for k, v in e["by_platform"].items()},
            "series": [round(e["days"].get(d, 0.0), 2) for d in all_days],
        })
    products.sort(key=lambda x: -x["heat"])

    # 4. 关键词 / 主题榜
    kw = Counter()
    topic_counter = Counter()
    for q in scored:
        for w in q.get("keywords") or []:
            kw[w] += 1
        for t in q.get("topics") or []:
            topic_counter[t] += 1

    # 5. SOV（仅 B 站「品类关键词」抽样口径）
    #    分母必须是品类词搜索得到的抽样全集；若把品牌词搜索结果也放进分母，
    #    分子分母会同时被品牌内容填满，份额被系统性抬高，因此这里严格只用 category 组。
    bili = [q for q in scored if q.get("platform") == "bilibili"]
    universe = [q for q in bili if q.get("sov_group") == "category"]
    brand_posts = [q for q in universe if q.get("products")]
    denom_all = sum(q["raw_score"] for q in universe)
    sov_overall = (sum(q["raw_score"] for q in brand_posts) / denom_all
                   if denom_all > 0 else None)
    sov_daily = {}
    for d in all_days:
        u = [q for q in universe if (q.get("published_at") or "")[:10] == d]
        b = [q for q in u if q.get("products")]
        denom = sum(q["raw_score"] for q in u)
        sov_daily[d] = round(100.0 * sum(q["raw_score"] for q in b) / denom, 2) if denom > 0 else None

    # 6. 渗透率代理
    pen_cfg = config.get("penetration", {})
    valid_sov = [(d, v) for d, v in sov_daily.items() if v is not None]
    base_sov = valid_sov[0][1] if valid_sov else None
    anchor_value = pen_cfg.get("anchor_value")
    anchor_sov = pen_cfg.get("anchor_sov")
    if anchor_value is not None and anchor_sov is None and pen_cfg.get("anchor_date"):
        anchor_sov = sov_daily.get(pen_cfg["anchor_date"])
    if anchor_value is not None and not anchor_sov and sov_overall:
        anchor_sov = sov_overall
    pen_series = []
    for d in all_days:
        v = sov_daily.get(d)
        item = {"day": d, "index": None, "estimated": None}
        if v is not None and base_sov:
            item["index"] = round(100.0 * v / base_sov, 2)
        if v is not None and anchor_value is not None and anchor_sov:
            item["estimated"] = round(float(anchor_value) * v / float(anchor_sov), 4)
        pen_series.append(item)

    # 7. 平台数据覆盖度
    coverage = []
    for key, label in PLATFORM_LABELS.items():
        ps = [q for q in scored if q.get("platform") == key]
        coverage.append({
            "platform": label,
            "posts": len(ps),
            "with_views": sum(1 for q in ps if q.get("views") is not None),
            "with_likes": sum(1 for q in ps if q.get("likes") is not None),
            "heat": round(sum(q["heat"] for q in ps), 2),
        })

    # 8. 近 7 天 vs 前 7 天动能
    recent = sum(x["heat"] for x in daily_series[-7:])
    previous = sum(x["heat"] for x in daily_series[-14:-7]) if len(daily_series) >= 14 else 0.0
    momentum = round(100.0 * (recent - previous) / previous, 2) if previous > 0 else None

    top_posts = sorted(scored, key=lambda x: -x["heat"])[:int(config.get("top_n_posts", 40))]

    return {
        "generated_at": now_bj_str(),
        "days": all_days,
        "daily_series": daily_series,
        "products": products,
        "keywords": kw.most_common(25),
        "topics": topic_counter.most_common(20),
        "sov": {"overall": round(sov_overall * 100, 2) if sov_overall is not None else None,
                "daily": sov_daily,
                "universe_posts": len(universe),
                "brand_posts": len(brand_posts),
                "note": "仅 B 站品类关键词搜索抽样口径；分子=抽样中提及品牌/旗下 IP 的内容，"
                        "分母=品类词抽样全集。品牌词搜索结果只计入热度，不进入 SOV 分母，避免自我强化偏差"},
        "penetration": {
            "series": pen_series,
            "anchor_value": anchor_value,
            "anchor_label": pen_cfg.get("anchor_label", ""),
            "calibrated": anchor_value is not None and anchor_sov is not None,
            "disclaimer": pen_cfg.get("disclaimer", ""),
        },
        "coverage": coverage,
        "momentum_7d_pct": momentum,
        "totals": {
            "posts": len(scored),
            "heat": round(sum(q["heat"] for q in scored), 2),
            "engagement": round(sum(q["raw_score"] for q in scored), 2),
            "products": len(products),
        },
        "top_posts": top_posts,
    }

