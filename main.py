#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""popmart-radar 主程序（只用 Python 标准库即可运行）

常用命令：
    python3 main.py --validate     # 体检：检查配置、依赖、B站接口是否连通
    python3 main.py --demo         # 用模拟数据完整跑一遍（验证程序能跑）
    python3 main.py --live         # 真实采集 + 计算 + 生成看板
    python3 main.py --status       # 查看数据库里已有多少数据
    python3 main.py --init         # 只初始化数据库

不带参数时默认执行 --live。
"""
import argparse
import json
import os
import sys
import traceback
from core.clock import now_bj

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core import metrics, report, store  # noqa: E402
from collectors import bilibili, wechat, xhs, demo  # noqa: E402

CONFIG_PATH = os.path.join(ROOT, "config.json")
LOG_DIR = os.path.join(ROOT, "logs")


class Logger:
    def __init__(self):
        os.makedirs(LOG_DIR, exist_ok=True)
        self.path = os.path.join(LOG_DIR, "run_%s.log" % now_bj().strftime("%Y%m%d"))

    def __call__(self, msg):
        line = "[%s] %s" % (now_bj().strftime("%H:%M:%S"), msg)
        print(line, flush=True)
        try:
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except OSError:
            pass


def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def cmd_init(log):
    store.init_db(ROOT)
    log("数据库已就绪：%s" % store.db_path(ROOT))
    return 0


def cmd_status(config, log):
    s = store.status(ROOT)
    if not s.get("initialized"):
        log("数据库还未初始化，请先运行：python3 main.py --init")
        return 1
    log("数据库：%s" % store.db_path(ROOT))
    log("内容总数：%d（其中演示数据 %d 条）" % (s["posts_total"], s["posts_demo"]))
    log("真实数据分平台：%s" % (s["by_platform"] or "暂无"))
    log("快照记录：%d" % s["snapshots"])
    log("最近一次运行：%s" % (s["last_run"] or "无"))
    return 0


def cmd_validate(config, log):
    """给编程小白的自检：逐项打勾，明确告诉你哪里不通。"""
    log("========== 开始体检 ==========")
    ok = True

    log("[1/7] Python 版本：%s（需 3.8 以上）" % sys.version.split()[0])
    if sys.version_info < (3, 8):
        log("      ✗ 版本过低"); ok = False
    else:
        log("      ✓ 通过")

    log("[2/7] 配置文件 config.json")
    try:
        cfg = load_config()
        log("      ✓ 可正常解析，品牌=%s，统计窗口=%s 天"
            % (cfg.get("brand"), cfg.get("lookback_days")))
    except Exception as e:
        log("      ✗ 解析失败：%s" % e); return 1

    log("[3/7] 目录可写性")
    for d in ("data", "output", "logs"):
        p = os.path.join(ROOT, d)
        try:
            os.makedirs(p, exist_ok=True)
            with open(os.path.join(p, ".writetest"), "w") as f:
                f.write("ok")
            os.remove(os.path.join(p, ".writetest"))
            log("      ✓ %s/ 可写" % d)
        except Exception as e:
            log("      ✗ %s/ 不可写：%s" % (d, e)); ok = False

    log("[4/7] 数据库")
    try:
        store.init_db(ROOT)
        log("      ✓ SQLite 正常")
    except Exception as e:
        log("      ✗ 数据库异常：%s" % e); ok = False

    log("[5/7] 中文分词（可选增强）")
    try:
        import jieba  # noqa
        log("      ✓ 已安装 jieba，关键词抽取效果更好")
    except ImportError:
        log("      ✓ 未安装 jieba，将使用内置产品/主题词典（不影响运行）")

    log("[6/7] 手动导入文件")
    for rel in (cfg.get("wechat", {}).get("links_file"),
                cfg.get("wechat", {}).get("reads_file"),
                cfg.get("xiaohongshu", {}).get("csv_file")):
        if not rel:
            continue
        p = os.path.join(ROOT, rel)
        log("      %s %s" % ("✓ 存在" if os.path.exists(p) else "· 尚未创建（可选）", rel))

    log("[7/7] B站公开接口连通性（真实发一次请求）")
    try:
        from core import http
        cookie = bilibili.fetch_cookie(timeout=10)
        d = http.fetch_json(
            "https://api.bilibili.com/x/web-interface/search/type",
            params={"search_type": "video", "keyword": "泡泡玛特", "page": 1, "order": "pubdate"},
            headers={"Referer": "https://search.bilibili.com/", "Cookie": cookie},
            timeout=15, retries=2)
        n = len((d.get("data") or {}).get("result") or [])
        log("      ✓ 连通，code=%s，返回 %d 条（B站数据可用）" % (d.get("code"), n))
        if d.get("code") != 0:
            ok = False
    except Exception as e:
        log("      ✗ B站接口暂不可达：%s" % e)
        log("        这不影响公众号/小红书导入功能，也不影响 --demo 演示；"
            "若服务器在境内仍持续失败，多为临时风控，稍后重跑即可。")
        # 不判为整体失败：B站不通仍可跑导入数据

    log("========== 体检结束：%s ==========" % ("全部关键项通过" if ok else "存在需处理项（见上方 ✗）"))
    return 0 if ok else 1


def _run_collectors(config, log, mode):
    notes, errors, posts = [], [], []
    if mode == "demo":
        jobs = [("演示数据", demo.collect)]
    else:
        jobs = [("B站", bilibili.collect), ("微信公众号", wechat.collect), ("小红书", xhs.collect)]
    for name, fn in jobs:
        log("开始采集：%s ..." % name)
        try:
            r = fn(config, ROOT, log=log)
            posts.extend(r.get("posts") or [])
            notes.extend(["[%s] %s" % (name, n) for n in r.get("notes") or []])
            errors.extend(["[%s] %s" % (name, e) for e in r.get("errors") or []])
            log("  → 获得 %d 条" % len(r.get("posts") or []))
            for e in (r.get("errors") or [])[:3]:
                log("  ! %s" % e)
        except Exception as e:
            errors.append("[%s] 采集器异常：%s" % (name, e))
            log("  ✗ 采集器异常：%s" % e)
            log(traceback.format_exc())
    return posts, notes, errors


def run_pipeline(config, log, mode):
    store.init_db(ROOT)
    if mode == "demo":
        store.delete_demo(ROOT)
        log("已清除旧的演示数据")
    else:
        removed = store.delete_demo(ROOT)
        if removed:
            log("已清除 %d 条演示数据，切换为真实数据" % removed)

    posts, notes, errors = _run_collectors(config, log, mode)
    written = store.upsert_posts(ROOT, posts)
    log("写入数据库：%d 条" % written)

    lookback = int(config.get("lookback_days", 60))
    if mode == "demo":
        db_posts = store.fetch_posts(ROOT, days=lookback, only_demo=True)
    else:
        db_posts = store.fetch_posts(ROOT, days=lookback, include_demo=False)
    if not db_posts:
        errors.append("数据库里没有任何可用于出报告的内容。"
                      "可先运行 python3 main.py --demo 验证流程，或按说明书补录公众号/小红书数据。")
    log("参与计算的内容：%d 条" % len(db_posts))

    m = metrics.compute(db_posts, config, days=lookback)
    store.update_scores(ROOT, m["top_posts"])
    daily_rows = []
    for d in m["daily_series"]:
        daily_rows.append({"day": d["day"], "scope": "ALL", "metric": "heat", "value": d["heat"]})
        daily_rows.append({"day": d["day"], "scope": "ALL", "metric": "posts", "value": d["posts"]})
    store.save_daily_metrics(ROOT, daily_rows)

    paths = report.write_all(ROOT, m, mode, notes, errors, config)
    status = "ok" if not errors else "partial"
    store.log_run(ROOT, mode, status,
                  "新增/更新 %d 条；报告内容 %d 条；错误 %d 条" % (written, len(db_posts), len(errors)))

    log("")
    log("========== 运行完成 ==========")
    log("数据模式：%s" % ("演示数据（模拟）" if mode == "demo" else "真实采集"))
    log("内容总数：%d ｜ 近7日热度：%.0f ｜ 抽样SOV：%s"
        % (m["totals"]["posts"], sum(d["heat"] for d in m["daily_series"][-7:]),
           ("%.2f%%" % m["sov"]["overall"]) if m["sov"]["overall"] is not None else "—"))
    log("看板 HTML ：%s" % paths["dashboard"])
    log("中文简报 ：%s" % paths["markdown"])
    log("数据 JSON ：%s" % paths["json"])
    if errors:
        log("提示：本次有 %d 条采集异常，已如实记录在看板顶部，未用假数据填补。" % len(errors))
    log("==============================")
    return 0


def main():
    parser = argparse.ArgumentParser(description="泡泡玛特社媒热度雷达")
    g = parser.add_mutually_exclusive_group()
    g.add_argument("--demo", action="store_true", help="用模拟数据完整跑一遍")
    g.add_argument("--live", action="store_true", help="真实采集（默认）")
    g.add_argument("--status", action="store_true", help="查看数据库状态")
    g.add_argument("--init", action="store_true", help="初始化数据库")
    g.add_argument("--validate", action="store_true", help="体检：检查环境与接口")
    args = parser.parse_args()

    log = Logger()
    try:
        config = load_config()
        if args.init:
            return cmd_init(log)
        if args.status:
            return cmd_status(config, log)
        if args.validate:
            return cmd_validate(config, log)
        mode = "demo" if args.demo else "live"
        return run_pipeline(config, log, mode)
    except FileNotFoundError as e:
        log("找不到文件：%s。请确认你在项目目录里运行，且 config.json 存在。" % e)
        return 1
    except json.JSONDecodeError as e:
        log("config.json 格式错误（多半是多写了逗号或注释）：%s" % e)
        return 1
    except Exception as e:
        log("程序异常：%s" % e)
        log(traceback.format_exc())
        log("请把以上报错发给 WorkBuddy，或先运行 python3 main.py --validate 体检。")
        return 1


if __name__ == "__main__":
    sys.exit(main())
