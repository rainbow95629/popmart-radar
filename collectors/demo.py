"""演示数据生成器：只用于「验证程序能跑通」，绝不用于投资判断。

特点：
- 固定随机种子，每次生成结果一致，方便复现与截图
- 覆盖三个平台、多个 IP、明显的上升/回落/新品峰值，方便验证图表是否正常
- 每条记录 is_demo=1 且带醒目口径说明；切换真实数据时会自动清除
"""
import random
from datetime import timedelta

from core import keywords
from collectors import empty_result, make_post, today_bj

PRODUCT_TREND = {
    "LABUBU / THE MONSTERS": (0.26, 0.44, 0.30),
    "CRYBABY": (0.08, 0.14, 0.23),
    "MOLLY": (0.16, 0.13, 0.11),
    "SKULLPANDA": (0.13, 0.10, 0.09),
    "DIMOO": (0.12, 0.08, 0.07),
    "星星人": (0.05, 0.06, 0.11),
    "HIRONO 小野": (0.10, 0.03, 0.05),
    "HACIPUPU": (0.10, 0.02, 0.04),
}

PRODUCT_WORDS = {
    "LABUBU / THE MONSTERS": "LABUBU 拉布布",
    "CRYBABY": "CRYBABY 哭娃",
    "MOLLY": "MOLLY 茉莉",
    "SKULLPANDA": "SKULLPANDA",
    "DIMOO": "DIMOO",
    "星星人": "星星人",
    "HIRONO 小野": "Hirono 小野",
    "HACIPUPU": "HACIPUPU",
}

TOPICS = ["新品发售", "开箱", "隐藏款", "联名限定", "补货", "二手溢价",
          "门店快闪", "海外泰国", "娃衣改娃", "抽盒", "财报", "真假鉴定"]
PURE_CATEGORY_TITLES = [
    "潮玩展会随手拍，今天收获满满",
    "盲盒开箱日常，柜子又满了",
    "谷子店探店 vlog｜周末逛了两小时",
    "手办柜整理记录，顺便聊聊收藏",
    "线下潮玩市集实拍，人真的很多",
]
TITLES = [
    "{p} {t} 实测，这次真的值吗？",
    "逛了三家店才买到 {p}｜{t} 全记录",
    "{p} {t} 深度聊聊，说点不一样的",
    "别急着买 {p}，先看完这条 {t}",
    "{p} 又上热搜了：{t} 到底怎么回事",
    "从 {t} 看 {p} 的热度还能持续多久",
]


def _weighted_pick(rng, phase):
    names = list(PRODUCT_TREND.keys())
    weights = [PRODUCT_TREND[n][phase] for n in names]
    return rng.choices(names, weights=weights, k=1)[0]


def collect(config, root, log=print):
    out = empty_result()
    rng = random.Random(20261105)
    days = int(config.get("lookback_days", 60))
    today = today_bj()
    serial = 0

    for i in range(days):
        day = (today - timedelta(days=days - 1 - i)).strftime("%Y-%m-%d")
        phase = 0 if i < days / 3 else (1 if i < days * 2 / 3 else 2)
        is_spike = (i == int(days * 0.58))  # 模拟一次联名新品发售峰值

        # ---- B 站 ----
        for _ in range(rng.randint(4, 8) * (3 if is_spike else 1)):
            serial += 1
            topic = rng.choice(TOPICS)
            grp = "brand" if rng.random() < 0.60 else "category"
            pure = (grp == "category" and rng.random() < 0.62)
            if pure:
                # 纯品类讨论、未提及品牌 → 构成 SOV 的分母但不属于分子
                title = rng.choice(PURE_CATEGORY_TITLES)
                text = title + " 潮玩 盲盒 " + topic
            else:
                prod = _weighted_pick(rng, phase)
                title = rng.choice(TITLES).format(p=PRODUCT_WORDS[prod], t=topic)
                text = title + " 泡泡玛特 潮玩 盲盒 " + topic
            if is_spike and not pure:
                title = "【重磅】LABUBU 联名新品今日发售｜" + title
                text = title + " 泡泡玛特 潮玩 盲盒 " + topic
            views = int(rng.uniform(4000, 160000) * (2.0 if is_spike else 1.0))
            a = keywords.analyze(text, config, use_jieba=True)
            out["posts"].append(make_post(
                platform="bilibili", external_id="DEMO-BV%04d" % serial,
                url="https://www.bilibili.com/video/DEMO%04d" % serial,
                title=title, author="演示UP主%d" % rng.randint(1, 40),
                published_at=day, content_snippet=text,
                views=views, likes=int(views * rng.uniform(0.02, 0.06)),
                comments=int(views * rng.uniform(0.003, 0.01)),
                collects=int(views * rng.uniform(0.006, 0.02)),
                danmaku=int(views * rng.uniform(0.002, 0.008)),
                shares=None,
                sov_group=grp,
                keywords=a["keywords"], products=a["products"], topics=a["topics"],
                metric_note="【演示数据】模拟生成，禁止用于投资判断", is_demo=1,
            ))

        # ---- 小红书 ----
        for _ in range(rng.randint(3, 6) * (2 if is_spike else 1)):
            serial += 1
            prod = _weighted_pick(rng, phase)
            topic = rng.choice(TOPICS)
            title = "%s %s 分享｜附购买攻略" % (PRODUCT_WORDS[prod], topic)
            likes = int(rng.uniform(150, 18000) * (1.8 if is_spike else 1.0))
            text = title + " 泡泡玛特 种草 " + topic
            a = keywords.analyze(text, config, use_jieba=True)
            out["posts"].append(make_post(
                platform="xiaohongshu", external_id="DEMO-XHS%04d" % serial,
                url="", title=title, author="演示博主%d" % rng.randint(1, 30),
                published_at=day, content_snippet=text,
                views=None,  # 小红书公开页面不展示浏览量
                likes=likes, collects=int(likes * rng.uniform(0.2, 0.6)),
                comments=int(likes * rng.uniform(0.04, 0.12)),
                shares=int(likes * rng.uniform(0.02, 0.08)), danmaku=None,
                keywords=a["keywords"], products=a["products"], topics=a["topics"],
                metric_note="【演示数据】模拟生成；views 留空模拟小红书不公开浏览量",
                is_demo=1,
            ))

        # ---- 公众号（每 3 天一篇）----
        if i % 3 == 0:
            serial += 1
            prod = _weighted_pick(rng, phase)
            title = "泡泡玛特｜%s 新品发售公告与门店信息" % PRODUCT_WORDS[prod]
            reads = int(rng.uniform(12000, 95000))
            text = title + " 新品 发售 会员 门店"
            a = keywords.analyze(text, config, use_jieba=True)
            out["posts"].append(make_post(
                platform="wechat", external_id="DEMO-WX%04d" % serial,
                url="", title=title, author="演示公众号", published_at=day,
                content_snippet=text, views=reads,
                likes=int(reads * rng.uniform(0.006, 0.02)),
                comments=int(reads * rng.uniform(0.001, 0.004)),
                shares=int(reads * rng.uniform(0.002, 0.01)),
                collects=None, danmaku=None,
                keywords=a["keywords"], products=a["products"], topics=a["topics"],
                metric_note="【演示数据】模拟生成；真实场景阅读量需人工补录或授权数据服务",
                is_demo=1,
            ))

    out["notes"].append("已生成 %d 条演示数据，覆盖 %d 天（固定随机种子，可复现）"
                        % (len(out["posts"]), days))
    out["notes"].append("⚠️ 演示数据是模拟的，只用来验证程序能跑，禁止用于任何投资判断。"
                        "运行 python3 main.py --live 会自动清除演示数据并切换真实数据。")
    return out
