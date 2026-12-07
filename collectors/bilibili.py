"""B 站采集器 —— 本项目中唯一「全自动、真实、免费、公开」的数据源。

数据来源：B 站公开 Web 搜索接口 /x/web-interface/search/type
可得字段：标题、简介、标签、发布时间、播放量(play)、点赞(like)、评论(review)、
         收藏(favorites)、弹幕(danmaku)、UP 主、BV 号
不可得字段：分享数、完播率、粉丝画像（搜索接口未提供，一律留空，不编造）

重要：
- 该接口需要 buvid3 Cookie，且偶发返回 HTML 风控页；本模块会自动取 Cookie + 重试。
- 采集的是「关键词搜索抽样结果」，不是 B 站全量数据，因此 SOV 只是抽样口径。
- 请控制频率（默认每个请求间隔 2 秒、每天 1~2 次），不要高频抓取。
"""
import re
import time
from datetime import timedelta

from core import http, keywords
from collectors import BJ_TZ, empty_result, make_post, to_num, today_bj, ts_to_date

SPI_URL = "https://api.bilibili.com/x/frontend/finger/spi"
SEARCH_URL = "https://api.bilibili.com/x/web-interface/search/type"
TAG_RE = re.compile(r"<[^>]+>")


def clean(s):
    return TAG_RE.sub("", str(s or "")).strip()


def fetch_cookie(timeout=15):
    """通过官方 finger/spi 接口获取 buvid3/buvid4，避免被判定为匿名爬虫。"""
    try:
        d = http.fetch_json(SPI_URL, timeout=timeout, retries=2)
        data = d.get("data") or {}
        b3, b4 = data.get("b_3"), data.get("b_4")
        if b3:
            cookie = "buvid3=%s; b_nut=%d" % (b3, int(time.time()))
            if b4:
                cookie += "; buvid4=%s" % b4
            return cookie
    except Exception:
        pass
    return "buvid3=auto-%dinfoc; b_nut=%d" % (int(time.time()), int(time.time()))


def search_once(keyword, page, cookie, begin_ts, end_ts, timeout=20):
    params = {
        "search_type": "video",
        "keyword": keyword,
        "order": "pubdate",
        "page": page,
        "pubtime_begin_s": begin_ts,
        "pubtime_end_s": end_ts,
    }
    headers = {"Referer": "https://search.bilibili.com/", "Cookie": cookie}
    d = http.fetch_json(SEARCH_URL, params=params, headers=headers,
                        timeout=timeout, retries=1)
    if d.get("code") != 0:
        raise http.HttpError("B站接口返回 code=%s msg=%s" % (d.get("code"), d.get("message")))
    return (d.get("data") or {}).get("result") or [], (d.get("data") or {}).get("numResults")


def collect(config, root, log=print):
    """返回统一结果 dict。"""
    out = empty_result()
    cfg = config.get("bilibili", {})
    if not cfg.get("enabled", True):
        out["notes"].append("B站采集已在 config.json 中关闭")
        return out

    brand_kws = cfg.get("brand_keywords", [])
    category_kws = cfg.get("category_keywords", [])
    pages = max(1, int(cfg.get("pages_per_keyword", 2)))
    interval = float(cfg.get("request_interval_sec", 2.0))
    timeout = float(cfg.get("timeout_sec", 20))
    max_retries = int(cfg.get("max_retries", 3))
    lookback = int(config.get("lookback_days", 60))

    now = today_bj()
    end_ts = int(now.timestamp())
    begin_ts = int((now - timedelta(days=lookback)).timestamp())

    cookie = fetch_cookie(timeout=timeout)
    merged = {}
    num_results_reported = []
    skipped_noise = 0

    brand_words = [str(w).lower() for w in brand_kws] + ["泡泡玛特", "popmart"]
    category_words = [str(w).lower() for w in category_kws]

    def is_relevant(text, cfg):
        """B站搜索结果相关性很宽泛，只保留确实提到品牌 / 旗下 IP / 品类词的内容。"""
        low = text.lower()
        if keywords.match_products(text, cfg):
            return True
        if any(w in low for w in brand_words):
            return True
        if any(w in low for w in category_words):
            return True
        return False

    for group, words in (("brand", brand_kws), ("category", category_kws)):
        for kw in words:
            got = 0
            for page in range(1, pages + 1):
                ok = False
                for attempt in range(1, max_retries + 1):
                    try:
                        items, total = search_once(kw, page, cookie, begin_ts, end_ts, timeout)
                        if total:
                            num_results_reported.append(int(total))
                        for it in items:
                            bvid = it.get("bvid")
                            if not bvid:
                                continue
                            text = " ".join([clean(it.get("title")), clean(it.get("description")),
                                             clean(it.get("tag"))])
                            if not is_relevant(text, config):
                                skipped_noise += 1
                                continue
                            rec = {
                                "bvid": bvid,
                                "group": group,  # 记录搜索来源：品牌词组 or 品类词组
                                "item": it,
                                "text": text,
                                "keyword": kw,
                            }
                            prev = merged.get(bvid)
                            # 同一视频被多个词搜到时，品类词组优先保留（SOV 分母只用品类词抽样）
                            if prev is None or (rec["group"] == "category" and prev["group"] != "category"):
                                merged[bvid] = rec
                        got += len(items)
                        ok = True
                        break
                    except Exception as e:
                        if attempt < max_retries:
                            cookie = fetch_cookie(timeout=timeout)  # 风控后换 Cookie
                            time.sleep(interval * attempt)
                        else:
                            out["errors"].append("B站关键词「%s」第 %d 页采集失败：%s" % (kw, page, e))
                time.sleep(interval)
                if not ok and page == 1:
                    break
            out["notes"].append("B站关键词「%s」获得 %d 条原始结果" % (kw, got))

    use_jieba = True
    for bvid, rec in merged.items():
        it = rec["item"]
        analysis = keywords.analyze(rec["text"], config, use_jieba=use_jieba)
        out["posts"].append(make_post(
            platform="bilibili",
            external_id=bvid,
            url="https://www.bilibili.com/video/%s" % bvid,
            title=clean(it.get("title")),
            author=clean(it.get("author")),
            published_at=ts_to_date(it.get("pubdate")),
            content_snippet=rec["text"][:500],
            views=to_num(it.get("play")),
            likes=to_num(it.get("like")),
            comments=to_num(it.get("review")),
            collects=to_num(it.get("favorites")),
            shares=None,
            danmaku=to_num(it.get("danmaku")),
            sov_group=rec["group"],
            keywords=analysis["keywords"],
            products=analysis["products"],
            topics=analysis["topics"],
            metric_note="B站公开搜索接口｜views=播放量 play；收藏=favorites；评论=review；分享数不可得(留空)",
        ))

    out["notes"].append(
        "B站合计去重 %d 条（已过滤 %d 条与品牌/品类无关的结果）；"
        "平台报告的相关结果总数上限参考值 %s（注意：B站搜索最多返回约1000条，属抽样）"
        % (len(merged), skipped_noise,
           max(num_results_reported) if num_results_reported else "未知")
    )
    if not merged:
        out["errors"].append("B站本次未采集到任何内容。可能原因：网络不通、被风控、时间窗口内无新内容。"
                            "本次不会编造数据，报告将沿用数据库里的历史记录。")
    return out
