"""小红书采集器 —— 导入通道 / 合规 API 通道（不做爬虫）。

必须说清楚的事实：
  1. 小红书普通网页端不公开「浏览量/阅读量」，公开展示的只有点赞、收藏、评论（部分有分享）。
  2. 官方开放平台 API 需要企业资质审核，个人开发者基本申请不到。
  3. 用 Cookie 模拟登录的爬虫违反平台规则、极易失效并可能导致账号被封，本方案不采用。

合规做法（本模块支持）：
  A. 从创作者后台（自己的号）/ 千瓜、新红、新榜声量通等合规工具导出 CSV
     → 放到 data/manual/xhs_notes.csv，本模块自动读取入库
  B. 若已获得小红书开放平台或合规数据服务商授权 → 填 config 的 third_party_api

CSV 支持中英文列名，必需列只有一个：标题（或链接）。互动列缺失一律留空，不填 0。
"""
import csv
import hashlib
import os

from core import http, keywords
from collectors import empty_result, make_post, to_num, today_bj

# CSV 列名兼容映射（左=内部字段，右=可识别的列名）
# 覆盖常见中英文列名 + 千瓜/新红/新榜导出习惯；更全的映射见 scripts/import_csv.py
COLUMN_ALIASES = {
    "date": ["date", "日期", "发布时间", "发布日期", "笔记发布时间", "publish_time",
             "pub_date", "pubdate", "published_at", "create_time", "time"],
    "title": ["title", "标题", "笔记标题", "内容标题", "note_title", "subject",
              "content", "正文", "文案"],
    "url": ["url", "链接", "笔记链接", "作品链接", "原文链接", "note_url", "link", "笔记id"],
    "author": ["author", "作者", "博主", "博主昵称", "达人", "达人昵称", "nickname",
               "昵称", "小红书号", "account", "user_name", "author_name", "账号"],
    "likes": ["likes", "点赞", "点赞数", "点赞量", "获赞", "赞", "like_count",
              "liked_count", "like_num", "digg_count"],
    "collects": ["collects", "收藏", "收藏数", "收藏量", "collect_count",
                 "collected_count", "fav_count", "favorite_count"],
    "comments": ["comments", "评论", "评论数", "评论量", "comment_count", "comment_num"],
    "shares": ["shares", "分享", "分享数", "分享量", "转发", "转发数",
               "share_count", "share_num"],
    "views": ["views", "浏览", "浏览量", "阅读", "阅读量", "观看量", "播放量",
              "曝光", "曝光量", "view_count", "read_count", "impression"],
    "content": ["content", "正文", "文案", "笔记内容", "内容", "描述",
                "desc", "description", "note_content"],
}


def _norm_header(h):
    # 去 BOM / 空白 / 下划线 / 连字符，兼容 "笔记 标题" / "note_title" 等写法
    s = (h or "").strip().lower().lstrip("\ufeff")
    for ch in (" ", "_", "-", "."):
        s = s.replace(ch, "")
    return s


def _get(row, key):
    for alias in COLUMN_ALIASES[key]:
        for col, val in row.items():
            if _norm_header(col) == alias.lower():
                return val
    return None


def _date_norm(v):
    if not v:
        return today_bj().strftime("%Y-%m-%d")
    s = str(v).strip()
    import re
    m = re.match(r"^(\d{4})[-/年.](\d{1,2})[-/月.](\d{1,2})", s)
    if m:
        return "%04d-%02d-%02d" % (int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return today_bj().strftime("%Y-%m-%d")


def read_csv(root, rel_path):
    path = os.path.join(root, rel_path)
    if not os.path.exists(path):
        return [], "未找到 %s（小红书导入表，可先跳过；格式见 xhs_notes.example.csv）" % rel_path
    rows = []
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if any(str(v or "").strip() for v in row.values()):
                rows.append(row)
    return rows, None


def collect(config, root, log=print):
    out = empty_result()
    cfg = config.get("xiaohongshu", {})
    if not cfg.get("enabled", True):
        out["notes"].append("小红书采集已关闭")
        return out

    rows, warn = read_csv(root, cfg.get("csv_file", "data/manual/xhs_notes.csv"))
    if warn:
        out["notes"].append(warn)

    api = cfg.get("third_party_api", {})
    if api.get("enabled") and api.get("endpoint"):
        try:
            headers = {"Authorization": "Bearer %s" % api.get("api_key", "")}
            d = http.fetch_json(api["endpoint"], params={"keyword": config.get("brand"), "page": 1},
                                headers=headers, timeout=20, retries=2)
            raw = d.get("data") or d.get("notes") or d.get("list") or []
            if isinstance(raw, dict):
                raw = raw.get("list") or raw.get("items") or []
            out["notes"].append("第三方小红书接口返回 %d 条（字段映射见本文件）" % len(raw))
            rows = list(rows) + [
                {"title": r.get("title") or r.get("note_title"),
                 "url": r.get("url") or r.get("note_id"),
                 "date": r.get("publish_time") or r.get("date"),
                 "likes": r.get("liked_count") or r.get("like_count"),
                 "collects": r.get("collected_count") or r.get("fav_count"),
                 "comments": r.get("comment_count"),
                 "shares": r.get("share_count"),
                 "views": r.get("view_count"),
                 "content": r.get("desc") or r.get("content")}
                for r in raw
            ]
        except Exception as e:
            out["errors"].append("第三方小红书接口调用失败：%s（本次跳过，不编造数据）" % e)

    use_jieba = True
    for idx, row in enumerate(rows):
        title = str(_get(row, "title") or "").strip()
        url = str(_get(row, "url") or "").strip()
        if not title and not url:
            continue
        text = " ".join([title, str(_get(row, "content") or "")])
        analysis = keywords.analyze(text, config, use_jieba=use_jieba)
        key = url or title
        out["posts"].append(make_post(
            platform="xiaohongshu",
            external_id=hashlib.md5(key.encode("utf-8")).hexdigest()[:16],
            url=url,
            title=title or "（无标题笔记）",
            author=str(_get(row, "author") or ""),
            published_at=_date_norm(_get(row, "date")),
            content_snippet=text[:500],
            views=to_num(_get(row, "views")),
            likes=to_num(_get(row, "likes")),
            collects=to_num(_get(row, "collects")),
            comments=to_num(_get(row, "comments")),
            shares=to_num(_get(row, "shares")),
            danmaku=None,
            sov_group=None,
            keywords=analysis["keywords"],
            products=analysis["products"],
            topics=analysis["topics"],
            metric_note="小红书｜公开页面不展示浏览量，views 仅在后台/授权数据可提供时填写，否则留空",
        ))

    blank_views = sum(1 for p in out["posts"] if p["views"] is None)
    out["notes"].append("小红书导入 %d 条，其中 %d 条无浏览量（属正常，平台不公开）"
                        % (len(out["posts"]), blank_views))
    return out
