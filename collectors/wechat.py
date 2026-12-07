"""微信公众号采集器 —— 半自动 / 合规通道。

必须说清楚的事实：
  微信公众平台官方数据接口（datacube/*）只对「你自己运营的认证公众号」开放，
  第三方拿不到别人公众号（例如泡泡玛特官方号）的阅读量。
  想拿到竞品阅读量，只有两条合规路径：
    A. 购买合规第三方数据服务（新榜、清博、极致了等）→ 填 config 的 third_party_api
    B. 人工从公众号后台 / 数据服务网页导出 → 填 data/manual/wechat_reads.csv

本模块能自动做的：
  1. 读取你维护的「文章链接清单」，抓标题、发布时间、摘要 → 提取关键词（真实可得）
  2. 关联人工补录的阅读量 CSV
  3. 若配置了合规第三方 API，则自动拉取文章列表 + 阅读量
拿不到的字段一律留空 None，绝不用 0 或估算值冒充。
"""
import csv
import hashlib
import html as html_lib
import json
import os
import re

from core import http, keywords
from collectors import empty_result, make_post, to_num, today_bj

TITLE_PATTERNS = [
    r'var\s+msg_title\s*=\s*["\'](.*?)["\']',
    r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\'](.*?)["\']',
    r'<h1[^>]*class=["\'][^"\']*rich_media_title[^"\']*["\'][^>]*>(.*?)</h1>',
    r'<title>(.*?)</title>',
]
TIME_PATTERNS = [
    r'var\s+ct\s*=\s*["\'](\d{10})["\']',
    r'var\s+publish_time\s*=\s*["\'](.*?)["\']',
    r'<em[^>]+id=["\']publish_time["\'][^>]*>(.*?)</em>',
]
DESC_PATTERNS = [
    r'<meta[^>]+name=["\']description["\'][^>]+content=["\'](.*?)["\']',
    r'var\s+msg_desc\s*=\s*["\'](.*?)["\']',
]

# 第三方数据服务返回字段名映射：不同服务商字段名不同，按你买的服务文档改这里即可
THIRD_PARTY_FIELD_MAP = {
    "title": ["title", "msg_title", "article_title"],
    "url": ["url", "article_url", "content_url", "link"],
    "date": ["publish_time", "pub_time", "post_date", "date"],
    "reads": ["read_num", "read_count", "reads", "view_count", "阅读数"],
    "likes": ["like_num", "old_like_num", "likes", "点赞数"],
    "wow": ["wow_num", "share_num", "在看数"],
    "comments": ["comment_num", "comments", "评论数"],
    "shares": ["share_num", "forward_num", "转发数"],
}


def _first(patterns, text):
    for p in patterns:
        m = re.search(p, text, re.S | re.I)
        if m:
            return html_lib.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip()
    return ""


def _pick(d, keys):
    for k in keys:
        if k in d and d[k] not in (None, ""):
            return d[k]
    return None


def _date_norm(v):
    if not v:
        return today_bj().strftime("%Y-%m-%d")
    s = str(v).strip()
    if re.match(r"^\d{10}$", s):
        from collectors import ts_to_date
        return ts_to_date(int(s))
    m = re.match(r"^(\d{4})[-/年](\d{1,2})[-/月](\d{1,2})", s)
    if m:
        return "%04d-%02d-%02d" % (int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return today_bj().strftime("%Y-%m-%d")


def load_links(root, rel_path):
    path = os.path.join(root, rel_path)
    if not os.path.exists(path):
        return [], "未找到 %s（可选文件，可先跳过）" % rel_path
    with open(path, "r", encoding="utf-8-sig") as f:
        data = json.load(f)
    if isinstance(data, dict):
        data = data.get("articles") or data.get("links") or []
    return data, None


def load_reads(root, rel_path):
    path = os.path.join(root, rel_path)
    if not os.path.exists(path):
        return {}, "未找到 %s（阅读量补录表，可先跳过）" % rel_path
    out = {}
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            key = (row.get("url") or row.get("链接") or row.get("title") or "").strip()
            if key:
                out[key] = row
    return out, None


def fetch_article(url, timeout=15):
    """抓取公开文章页的标题/时间/摘要。抓不到就返回空，不影响整体流程。"""
    try:
        text, _ = http.fetch(url, timeout=timeout, retries=1)
    except Exception:
        return "", "", ""
    return (_first(TITLE_PATTERNS, text), _first(TIME_PATTERNS, text),
            _first(DESC_PATTERNS, text))


def collect(config, root, log=print):
    out = empty_result()
    cfg = config.get("wechat", {})
    if not cfg.get("enabled", True):
        out["notes"].append("微信公众号采集已关闭")
        return out

    links, warn = load_links(root, cfg.get("links_file", "data/manual/wechat_links.json"))
    if warn:
        out["notes"].append(warn)
    reads, warn = load_reads(root, cfg.get("reads_file", "data/manual/wechat_reads.csv"))
    if warn:
        out["notes"].append(warn)

    seen = set()
    entries = []
    for item in links:
        if isinstance(item, str):
            item = {"url": item}
        url = (item.get("url") or item.get("链接") or "").strip()
        if not url:
            continue
        title = item.get("title") or item.get("标题") or ""
        pub = item.get("date") or item.get("日期") or ""
        desc = item.get("summary") or item.get("摘要") or ""
        if not title or not pub:
            t, p, d = fetch_article(url, timeout=15)
            title = title or t
            pub = pub or p
            desc = desc or d
        entry = dict(item)
        entry.update({"url": url, "title": title, "date": pub, "summary": desc})
        entries.append(entry)
        seen.add(url)

    # 合规第三方 API（需自行购买并配置）
    api = cfg.get("third_party_api", {})
    if api.get("enabled") and api.get("endpoint"):
        try:
            headers = {"Authorization": "Bearer %s" % api.get("api_key", "")}
            d = http.fetch_json(api["endpoint"], params={"keyword": config.get("brand"), "page": 1},
                                headers=headers, timeout=20, retries=2)
            raw = d.get("data") or d.get("list") or d.get("articles") or []
            if isinstance(raw, dict):
                raw = raw.get("list") or raw.get("items") or []
            for r in raw:
                url = str(_pick(r, THIRD_PARTY_FIELD_MAP["url"]) or "")
                row = {
                    "url": url,
                    "title": _pick(r, THIRD_PARTY_FIELD_MAP["title"]) or "",
                    "date": _pick(r, THIRD_PARTY_FIELD_MAP["date"]) or "",
                    "reads": _pick(r, THIRD_PARTY_FIELD_MAP["reads"]),
                    "likes": _pick(r, THIRD_PARTY_FIELD_MAP["likes"]),
                    "wow": _pick(r, THIRD_PARTY_FIELD_MAP["wow"]),
                    "comments": _pick(r, THIRD_PARTY_FIELD_MAP["comments"]),
                    "shares": _pick(r, THIRD_PARTY_FIELD_MAP["shares"]),
                }
                if url and url in seen:
                    for e in entries:
                        if e["url"] == url:
                            e.update(row)
                else:
                    entries.append(row)
                    seen.add(url)
            out["notes"].append("第三方公众号数据接口返回 %d 条" % len(raw))
        except Exception as e:
            out["errors"].append("第三方公众号接口调用失败：%s（本次跳过，不编造数据）" % e)

    use_jieba = True
    for idx, e in enumerate(entries):
        url = e["url"]
        title = e.get("title") or url
        text = " ".join([str(title), str(e.get("summary") or "")])
        analysis = keywords.analyze(text, config, use_jieba=use_jieba)
        extra = reads.get(url) or reads.get(title) or {}
        reads_v = to_num(e.get("reads") or extra.get("reads") or extra.get("阅读量") or extra.get("阅读人数"))
        likes_v = to_num(e.get("likes") or e.get("wow") or extra.get("likes") or extra.get("在看") or extra.get("点赞"))
        comments_v = to_num(e.get("comments") or extra.get("comments") or extra.get("评论"))
        shares_v = to_num(e.get("shares") or extra.get("shares") or extra.get("转发"))
        out["posts"].append(make_post(
            platform="wechat",
            external_id=e.get("id") or hashlib.md5(url.encode("utf-8")).hexdigest()[:16],
            url=url,
            title=title,
            author=e.get("author") or "泡泡玛特官方公众号（待核）",
            published_at=_date_norm(e.get("date")),
            content_snippet=text[:500],
            views=reads_v,
            likes=likes_v,
            comments=comments_v,
            shares=shares_v,
            collects=None,
            danmaku=None,
            sov_group=None,
            keywords=analysis["keywords"],
            products=analysis["products"],
            topics=analysis["topics"],
            metric_note="公众号｜阅读量仅来自人工补录或已授权的第三方数据服务；"
                        "微信不向第三方公开竞品阅读量，缺失时留空",
        ))

    missing = sum(1 for p in out["posts"] if p["views"] is None)
    out["notes"].append("公众号共 %d 篇，其中 %d 篇缺少阅读量（未补录）" % (len(out["posts"]), missing))
    if not out["posts"]:
        out["notes"].append("提示：把文章链接填进 data/manual/wechat_links.json 即可自动提取标题与关键词；"
                            "格式见 wechat_links.example.json")
    return out
