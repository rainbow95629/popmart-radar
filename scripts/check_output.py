#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""发布前门禁：决定本次采集结果能不能提交到仓库、对外公开。

为什么需要它
------------
旧架构里服务器 24 小时在线，采集失败时看板仍会用「数据库里的历史记录」
重新生成一份报告，并把 generated_at 刷新成当天。这样下游自动化读到的是
「今天的数据」，实质却是历史数据 —— 属于假完成。

新架构（GitHub Actions 境外出口 IP）还可能遇到 B站风控返回 0 条。
本门禁在提交前做最后一道检查：**本次没有真实采到，就不刷新公开产出**。
公开地址会保留上一期（generated_at 仍是昨天），下游自动化读到后
按既定前置检查判定「今日数据未就绪」，不会误用、也不会用假数据填补。

检查项全部取自 output/data.json 里真实存在的字段，不做任何推算。
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core.clock import today_bj_str  # noqa: E402

DATA_PATH = os.path.join(ROOT, "output", "data.json")

# 采集器在完全没采到时会写入这条 error（见 collectors/bilibili.py）
FATAL_MARKERS = ["B站本次未采集到任何内容"]
# 采集器每次都会写这条 note，用来确认「本次」确实采到了内容
COLLECT_NOTE_RE = re.compile(r"B站合计去重\s*(\d+)\s*条")


def fail(msg):
    print("  ✗ %s" % msg)


def ok(msg):
    print("  ✓ %s" % msg)


def main():
    print("========== 发布前门禁校验 ==========")
    print("北京时间今天：%s" % today_bj_str())

    if not os.path.exists(DATA_PATH):
        fail("找不到 %s，本次不发布" % DATA_PATH)
        return 1
    try:
        with open(DATA_PATH, "r", encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        fail("data.json 无法解析：%s，本次不发布" % e)
        return 1

    passed = True

    # 1) 数据模式：demo 一律不得发布
    mode = d.get("mode")
    if mode == "live":
        ok("数据模式 = live（真实采集）")
    else:
        fail("数据模式 = %s，模拟/演示数据禁止发布" % mode)
        passed = False

    # 2) 生成时间必须是北京时间当天
    gen = str(d.get("generated_at") or "")
    if gen[:10] == today_bj_str():
        ok("生成时间 = %s（北京时间当天）" % gen)
    else:
        fail("生成时间 = %s，不是今天；说明本次采集未产出新结果" % (gen or "空"))
        passed = False

    metrics = d.get("metrics") or {}
    notes = d.get("notes") or []
    errors = d.get("errors") or []

    # 3) 本次是否真的采到 B站内容（看采集日志，而不是看历史累计条数）
    collected = None
    for n in notes:
        m = COLLECT_NOTE_RE.search(str(n))
        if m:
            collected = int(m.group(1))
            break
    if collected is None:
        fail("采集日志里没有「B站合计去重 N 条」，无法确认本次采集结果")
        passed = False
    elif collected > 0:
        ok("本次 B站真实采集 %d 条" % collected)
    else:
        fail("本次 B站采集 0 条")
        passed = False

    # 4) 致命错误
    fatal = [e for e in errors if any(mk in str(e) for mk in FATAL_MARKERS)]
    if fatal:
        for e in fatal:
            fail("致命采集错误：%s" % e)
        passed = False
    else:
        ok("无致命采集错误")

    # 5) 兜底：报告里 B站覆盖数 > 0
    coverage = metrics.get("coverage") or []
    bili = [c for c in coverage
            if str(c.get("platform")) in ("B站", "bilibili")]
    bili_posts = sum(int(c.get("posts") or 0) for c in bili)
    if bili_posts > 0:
        ok("报告 B站内容数 = %d" % bili_posts)
    else:
        fail("报告里 B站内容数为 0")
        passed = False

    if errors:
        print("  · 本次另有 %d 条非致命采集提示，将如实写进 data.json 的 errors 字段（不用假数据填补）"
              % len(errors))

    print("======================================")
    if passed:
        print("✓ 门禁通过：允许提交 output/ 与历史快照")
        return 0
    print("✗ 门禁未通过：本次不提交、不刷新公开产出。")
    print("  公开地址保留上一期，generated_at 不更新，下游自动化会按规则判定「今日数据未就绪」。")
    return 1


if __name__ == "__main__":
    sys.exit(main())
