#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
合规数据服务导出 CSV  ->  采集器标准格式 的导入校验工具。

用途
----
把千瓜 / 新红 / 新榜声量通 / 创作者后台导出的原始 CSV，转成 popmart-radar
可以直接读取的 data/manual/xhs_notes.csv 或 data/manual/wechat_reads.csv。

铁律（与 collectors/ 保持一致）
----
1. 不做任何数据加工：数字、日期按原文搬运，由采集器 to_num / _date_norm 归一。
2. 缺失字段一律留空，绝不填 0，绝不估算，绝不臆造。
3. 未识别的源列会被明确列出，不静默丢弃 —— 由使用者决定是否需要补充映射。
4. 默认 dry-run（只报告不写文件）；加 --write 才写入，写入前自动备份原文件。

用法
----
  # 1) 预览（默认，不写任何文件）
  python3 scripts/import_csv.py --input ~/Downloads/qiangua_export.csv --schema xhs

  # 2) 确认映射无误后写入（自动备份原文件为 .bak.YYYYmmdd_HHMMSS）
  python3 scripts/import_csv.py --input ~/Downloads/qiangua_export.csv --schema xhs --write

  # 3) 公众号阅读量
  python3 scripts/import_csv.py --input ~/Downloads/newrank.csv --schema wechat_reads --write

  # 4) 若某列没识别出来，用 --map 手工指定（可重复）
  python3 scripts/import_csv.py --input x.csv --schema xhs --map "达人昵称=author" --write
"""
import argparse
import csv
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core.clock import now_bj_str  # noqa: E402

# 标准目标列（顺序即输出顺序）
SCHEMAS = {
    "xhs": ["date", "title", "url", "author", "likes", "collects",
            "comments", "shares", "views", "content"],
    "wechat_reads": ["url", "date", "title", "reads", "likes",
                     "comments", "shares", "source"],
}

# 列别名表：把各种服务商的列名归一到标准字段。
# 比较时统一去掉空格 / 下划线 / 连字符 / 大小写 / 全角括号内容，并做中文同义扩展。
ALIASES = {
    # ---- 小红书 ----
    "date": ["date", "日期", "发布时间", "发布日期", "笔记发布时间", "时间",
             "pubdate", "pub_date", "publish_time", "published_at", "create_time", "time"],
    "title": ["title", "标题", "笔记标题", "内容标题", "笔记名称", "作品标题",
              "note_title", "subject"],
    "url": ["url", "链接", "笔记链接", "作品链接", "原文链接", "笔记地址",
            "note_url", "link", "note_id", "笔记id"],
    "author": ["author", "作者", "博主", "博主昵称", "达人", "达人昵称", "账号",
               "昵称", "小红书号", "nickname", "user_name", "author_name"],
    "likes": ["likes", "点赞", "点赞数", "点赞量", "获赞", "赞", "like_count",
              "liked_count", "like_num", "digg_count"],
    "collects": ["collects", "收藏", "收藏数", "收藏量", "collect_count",
                 "collected_count", "fav_count", "favorite_count"],
    "comments": ["comments", "评论", "评论数", "评论量", "comment_count", "comment_num"],
    "shares": ["shares", "分享", "分享数", "分享量", "转发", "转发数",
               "share_count", "share_num"],
    "views": ["views", "浏览量", "阅读量", "观看量", "播放量", "曝光量",
              "view_count", "read_count", "impression"],
    "content": ["content", "正文", "内容", "笔记内容", "文案", "描述",
                "desc", "description", "note_content"],
    # ---- 公众号阅读量 ----
    "reads": ["reads", "阅读量", "阅读数", "阅读人数", "阅读次数",
              "read_num", "read_count", "views"],
    "source": ["source", "来源", "数据来源", "服务商", "来源渠道"],
}


def norm(s):
    """列名归一化：去空白/下划线/连字符/点/括号内容，转小写。"""
    s = str(s or "").strip().lower()
    for ch in (" ", "\t", "_", "-", ".", "（", "）", "(", ")", "\ufeff"):
        s = s.replace(ch, "")
    return s


ALIAS_NORM = {k: {norm(x) for x in v} for k, v in ALIASES.items()}


def detect_encoding(path):
    """依次尝试常见编码；返回第一个能完整解码的。"""
    for enc in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            with open(path, "r", encoding=enc, newline="") as f:
                f.read()
            return enc
        except UnicodeDecodeError:
            continue
    return None


def match_field(header, extra_map):
    """返回 (标准字段 or None, 匹配方式)。extra_map: norm(源列)->标准字段。"""
    h = norm(header)
    if not h:
        return None, ""
    if h in extra_map:
        return extra_map[h], "手工映射"
    for field, aliases in ALIAS_NORM.items():
        if h in aliases:
            return field, "别名表"
    # 宽松包含匹配：仅当唯一命中时才采用，避免歧义
    hits = [f for f, aliases in ALIAS_NORM.items()
            if any((a in h or h in a) and len(a) >= 2 for a in aliases)]
    if len(hits) == 1:
        return hits[0], "模糊匹配(唯一)"
    return None, ""


def read_rows(path, enc):
    with open(path, "r", encoding=enc, newline="") as f:
        reader = csv.reader(f)
        rows = [r for r in reader if any(str(c or "").strip() for c in r)]
    if not rows:
        return [], []
    return rows[0], rows[1:]


def main():
    ap = argparse.ArgumentParser(description="合规数据服务 CSV 导入校验工具（默认只预览不写入）")
    ap.add_argument("--input", required=True, help="服务商导出的原始 CSV 路径")
    ap.add_argument("--schema", required=True, choices=list(SCHEMAS),
                    help="目标格式：xhs=小红书笔记，wechat_reads=公众号阅读量")
    ap.add_argument("--write", action="store_true", help="确认后写入（写入前自动备份原文件）")
    ap.add_argument("--map", action="append", default=[], metavar="源列名=标准字段",
                    help="手工指定未识别列的映射，可重复使用")
    ap.add_argument("--target", help="自定义输出路径；默认按 schema 写入 data/manual/ 下")
    args = ap.parse_args()

    if not os.path.exists(args.input):
        print("✗ 找不到输入文件：%s" % args.input)
        sys.exit(1)

    extra_map = {}
    for m in args.map:
        if "=" not in m:
            print("✗ --map 格式应为 源列名=标准字段，收到：%s" % m)
            sys.exit(1)
        src, field = m.split("=", 1)
        if field.strip() not in SCHEMAS[args.schema]:
            print("✗ --map 的目标字段 %s 不在 %s 标准列中：%s"
                  % (field.strip(), args.schema, SCHEMAS[args.schema]))
            sys.exit(1)
        extra_map[norm(src)] = field.strip()

    enc = detect_encoding(args.input)
    if not enc:
        print("✗ 无法识别文件编码（已尝试 utf-8 / gb18030 / gbk）")
        sys.exit(1)
    header, rows = read_rows(args.input, enc)
    if not header:
        print("✗ CSV 为空或无表头")
        sys.exit(1)

    targets = SCHEMAS[args.schema]
    mapping = {}          # 列索引 -> 标准字段
    unmatched = []        # 未识别的源列
    print("=" * 68)
    print("合规 CSV 导入校验 · schema=%s" % args.schema)
    print("输入文件：%s" % args.input)
    print("编码：%s   数据行数：%d" % (enc, len(rows)))
    print("-" * 68)
    print("列映射报告：")
    used_fields = set()
    for i, h in enumerate(header):
        field, how = match_field(h, extra_map)
        if field and field not in used_fields:
            mapping[i] = field
            used_fields.add(field)
            print("  [%-3d] %-18s -> %-10s  (%s)" % (i, h.strip(), field, how))
        elif not field:
            unmatched.append(h.strip())
            print("  [%-3d] %-18s -> 未识别  (未使用，需人工确认)" % (i, h.strip()))
        else:
            print("  [%-3d] %-18s -> 跳过    (重复映射到 %s)" % (i, h.strip(), field))

    missing = [f for f in targets if f not in used_fields]
    print("-" * 68)
    print("未覆盖的标准字段（输出中留空，不填 0）：%s" % (", ".join(missing) if missing else "无"))
    if unmatched:
        print("⚠ 未识别的源列（已忽略，请确认是否重要）：%s" % ", ".join(unmatched))
    if "title" not in used_fields and "url" not in used_fields and args.schema == "xhs":
        print("⚠ 既没有识别到「标题」也没有「url」——采集器要求至少有一个，导入后不会入库。")

    if not rows:
        print("✗ 没有任何数据行，不写入。")
        sys.exit(1)

    # 字段填充率
    print("-" * 68)
    print("字段填充率（仅统计识别到的列）：")
    for field in targets:
        idxs = [i for i, f in mapping.items() if f == field]
        if not idxs:
            continue
        filled = sum(1 for r in rows if any(str(r[i] or "").strip() for i in idxs))
        print("  %-10s %d/%d (%.0f%%)" % (field, filled, len(rows), 100.0 * filled / len(rows)))

    if not args.write:
        print("=" * 68)
        print("· 这是预览（dry-run），未写入任何文件。确认映射无误后加 --write。")
        return

    out = args.target or os.path.join(
        ROOT, "data", "manual",
        "xhs_notes.csv" if args.schema == "xhs" else "wechat_reads.csv")
    if os.path.exists(out):
        ts = now_bj_str("%Y%m%d_%H%M%S")
        bak = "%s.bak.%s" % (out, ts)
        shutil.copy2(out, bak)
        print("-" * 68)
        print("已备份原文件：%s" % bak)

    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(targets)
        kept = 0
        for r in rows:
            record = [""] * len(targets)
            for i, field in mapping.items():
                if i < len(r):
                    record[targets.index(field)] = str(r[i] or "").strip()
            # 小红书：标题与 url 至少有一个，否则跳过（采集器同样会跳过）
            if args.schema == "xhs":
                ti, ui = targets.index("title"), targets.index("url")
                if not record[ti] and not record[ui]:
                    continue
            w.writerow(record)
            kept += 1
    print("=" * 68)
    print("✓ 已写入 %s（%d 行）" % (out, kept))
    print("下一步：python3 main.py --validate && bash scripts/run.sh --live")


if __name__ == "__main__":
    main()
