"""采集适配层。每个 collector 统一返回 dict: {posts: [...], notes: [...], errors: [...]}"""
from datetime import datetime, timedelta, timezone

BJ_TZ = timezone(timedelta(hours=8))


def today_bj():
    return datetime.now(BJ_TZ)


def ts_to_date(ts):
    try:
        return datetime.fromtimestamp(int(ts), BJ_TZ).strftime("%Y-%m-%d")
    except (TypeError, ValueError, OSError, OverflowError):
        return today_bj().strftime("%Y-%m-%d")


def to_num(v):
    """把 '1.2万' / '12,345' / '-' / None 统一转成 int 或 None。"""
    if v is None or v == "":
        return None
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, (int, float)):
        return int(v)
    s = str(v).strip().replace(",", "")
    if s in ("-", "--", "null", "None", "NaN", "暂无"):
        return None
    try:
        if s.endswith("万") or s.endswith("w") or s.endswith("W"):
            return int(float(s[:-1]) * 10000)
        if s.endswith("亿"):
            return int(float(s[:-1]) * 100000000)
        return int(float(s))
    except (ValueError, TypeError):
        return None


def make_post(**kw):
    """构造一条标准内容记录，未提供的指标一律为 None（绝不填 0 冒充真实数据）。"""
    base = {
        "platform": "", "external_id": "", "url": "", "title": "", "author": "",
        "published_at": "", "content_snippet": "",
        "views": None, "likes": None, "comments": None, "collects": None,
        "shares": None, "danmaku": None,
        "raw_score": 0.0, "heat": 0.0,
        "keywords": [], "products": [], "topics": [], "sov_group": None,
        "metric_note": "", "is_demo": 0,
    }
    base.update(kw)
    base["id"] = "%s:%s" % (base["platform"], base["external_id"])
    return base


def empty_result():
    return {"posts": [], "notes": [], "errors": []}
