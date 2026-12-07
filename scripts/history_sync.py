#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""历史数据同步器：让无服务器的 GitHub Actions 拥有「跨天记忆」。

问题
----
旧架构里 60 天窗口的内容都攒在服务器本地 ``data/radar.db``（SQLite）。
GitHub Actions 每次都是一台全新的 runner，本地文件不会跨次保留，
如果不做持久化，60 日趋势、7 日动能、SOV 序列会每天从零开始。

解法
----
把 posts 表导出成仓库内的纯文本快照 ``data/history.jsonl``（每行一条 JSON），
随代码一起提交；每次任务开始时 ``--restore`` 回灌 SQLite，
采集完成后 ``--export`` 写回，由 workflow 提交。

为什么用 .jsonl 而不是整个 .db 或一个大 JSON
-------------------------------------------
* SQLite 是二进制，git 每次都是全量 diff，仓库会迅速膨胀且无法审阅；
* 单个大 JSON 同理，且任何一条记录变动都会导致整文件重写；
* 每行一条、按 id 排序的紧凑 JSON，git diff 只显示真正变化的行，可审计、可回溯。

铁律（与项目其它模块一致）
--------------------------
1. 只搬运数据库中真实存在的记录，不推算、不补全、不造数；
2. 缺失字段保持 null，绝不填 0；
3. 演示数据（is_demo=1）一律不进快照，避免污染线上数据；
4. 导出结果为 0 条时，绝不覆盖已有的非空快照（防止一次空跑抹掉全部历史）。

用法
----
    python3 scripts/history_sync.py --restore   # 任务开始：快照 -> SQLite
    python3 scripts/history_sync.py --export    # 任务结束：SQLite -> 快照
    python3 scripts/history_sync.py --status    # 查看两边条数
"""
import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core import store  # noqa: E402
from core.clock import now_bj_str  # noqa: E402

SNAPSHOT_PATH = os.path.join(ROOT, "data", "history.jsonl")
SCHEMA_VERSION = 1


def _decode_list(v):
    """数据库里 keywords/products/topics 是 JSON 字符串，导出时还原成数组。"""
    if v is None or v == "":
        return []
    if isinstance(v, (list, tuple)):
        return list(v)
    try:
        parsed = json.loads(v)
        return parsed if isinstance(parsed, list) else []
    except (json.JSONDecodeError, TypeError):
        return []


def _encode_list(v):
    if isinstance(v, (list, tuple)):
        return json.dumps(list(v), ensure_ascii=False)
    if v is None or v == "":
        return "[]"
    return str(v)


def read_snapshot():
    """返回 (记录列表, 元数据)。文件不存在或为空时返回空列表，不报错。"""
    if not os.path.exists(SNAPSHOT_PATH):
        return [], {}
    rows = []
    meta = {}
    with open(SNAPSHOT_PATH, "r", encoding="utf-8") as f:
        for lineno, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            # 首行允许是元数据行（含 schema / exported_at / count）
            obj = json.loads(line)
            if lineno == 1 and "schema" in obj and "posts" not in obj:
                meta = obj
                continue
            if isinstance(obj, dict):
                rows.append(obj)
    return rows, meta


def restore():
    """快照 -> SQLite。不产生 snapshots 记录（避免制造假的互动量快照）。"""
    rows, meta = read_snapshot()
    store.init_db(ROOT)
    if not rows:
        print("[restore] 未找到历史快照或快照为空，本次从空库开始（不编造任何历史数据）")
        return 0

    con = store.connect(ROOT)
    cur = con.cursor()
    cols = ",".join(store.POST_COLUMNS)
    marks = ",".join("?" for _ in store.POST_COLUMNS)
    sql = "INSERT OR REPLACE INTO posts (%s) VALUES (%s)" % (cols, marks)
    n = 0
    for r in rows:
        row = {}
        for col in store.POST_COLUMNS:
            val = r.get(col)
            if col in ("keywords", "products", "topics"):
                val = _encode_list(val)
            elif col == "is_demo":
                val = 0  # 历史快照只存真实数据
            row[col] = val
        cur.execute(sql, [row[c] for c in store.POST_COLUMNS])
        n += 1
    con.commit()
    con.close()
    print("[restore] 已从快照回灌 %d 条真实内容（快照导出时间：%s）"
          % (n, meta.get("exported_at", "未记录")))
    return n


def export():
    """SQLite -> 快照。只导出真实数据；0 条时拒绝覆盖已有非空快照。"""
    if not os.path.exists(store.db_path(ROOT)):
        print("[export] ✗ 数据库不存在，拒绝导出（避免用空数据覆盖历史）")
        return 2

    con = store.connect(ROOT)
    cur = con.cursor()
    fetched = cur.execute(
        "SELECT * FROM posts WHERE is_demo=0 ORDER BY id"
    ).fetchall()
    con.close()
    rows = [dict(r) for r in fetched]

    if not rows:
        if os.path.exists(SNAPSHOT_PATH) and os.path.getsize(SNAPSHOT_PATH) > 0:
            print("[export] ✗ 数据库里没有真实内容，拒绝用空快照覆盖已有的 %s" % SNAPSHOT_PATH)
            return 2
        print("[export] · 数据库里没有真实内容，写出空快照")
    else:
        print("[export] 待导出真实内容 %d 条" % len(rows))

    os.makedirs(os.path.dirname(SNAPSHOT_PATH), exist_ok=True)
    tmp = SNAPSHOT_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        meta = {
            "schema": SCHEMA_VERSION,
            "exported_at": now_bj_str(),
            "timezone": "Asia/Shanghai",
            "count": len(rows),
            "note": "每行一条真实采集记录；字段缺失为 null，未做任何补全",
        }
        f.write(json.dumps(meta, ensure_ascii=False, separators=(",", ":")) + "\n")
        for r in rows:
            rec = {}
            for col in store.POST_COLUMNS:
                val = r.get(col)
                if col in ("keywords", "products", "topics"):
                    val = _decode_list(val)
                elif col == "is_demo":
                    val = 0
                rec[col] = val
            f.write(json.dumps(rec, ensure_ascii=False, separators=(",", ":")) + "\n")
    os.replace(tmp, SNAPSHOT_PATH)
    print("[export] ✓ 已写入 %s（%d 条，%d 字节）"
          % (SNAPSHOT_PATH, len(rows), os.path.getsize(SNAPSHOT_PATH)))
    return 0


def status():
    snap_rows, meta = read_snapshot()
    db_count = None
    if os.path.exists(store.db_path(ROOT)):
        con = store.connect(ROOT)
        db_count = con.execute("SELECT COUNT(*) FROM posts WHERE is_demo=0").fetchone()[0]
        con.close()
    print("快照文件：%s" % (SNAPSHOT_PATH if os.path.exists(SNAPSHOT_PATH) else "不存在"))
    print("快照条数：%d（导出时间：%s）" % (len(snap_rows), meta.get("exported_at", "—")))
    print("数据库真实内容：%s" % (db_count if db_count is not None else "数据库不存在"))
    return 0


def main():
    ap = argparse.ArgumentParser(description="历史快照 <-> SQLite 同步器")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--restore", action="store_true", help="任务开始：快照回灌数据库")
    g.add_argument("--export", action="store_true", help="任务结束：数据库导出为快照")
    g.add_argument("--status", action="store_true", help="查看两边条数")
    args = ap.parse_args()
    if args.restore:
        restore()
        return 0
    if args.export:
        return export()
    return status()


if __name__ == "__main__":
    sys.exit(main())
