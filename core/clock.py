#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""统一时间源：全项目一律使用北京时间（UTC+8）。

为什么必须集中管理
------------------
旧架构跑在一台把系统时区设成 Asia/Shanghai 的腾讯云服务器上，各模块直接调用
``datetime.now()`` 没问题。新架构跑在 GitHub Actions 的 ubuntu runner 上，
默认时区是 **UTC**，直接 ``datetime.now()`` 会让：

* ``output/data.json`` 的 ``generated_at`` 慢 8 小时 —— 下游自动化按「是否为当天」
  做前置检查时会误判「今日数据未就绪」；
* 60 天统计窗口的起算点偏 8 小时；
* 日志、运行记录的时间戳与北京时间对不上。

因此统一从本模块取时间。返回的是 **naive datetime / 字符串**，形态与原来的
``datetime.now()`` 完全一致，不改变 SQLite 与 data.json 里既有的时间格式。

不依赖第三方库（zoneinfo / pytz 都不需要），Actions 与本机行为一致。
"""
from datetime import datetime, timedelta, timezone

BJ_TZ = timezone(timedelta(hours=8))


def now_bj():
    """当前北京时间的 naive datetime（与 datetime.now() 返回形态一致）。"""
    return datetime.now(BJ_TZ).replace(tzinfo=None)


def now_bj_str(fmt="%Y-%m-%d %H:%M:%S"):
    """当前北京时间的格式化字符串。"""
    return now_bj().strftime(fmt)


def today_bj_str():
    """当前北京时间的日期字符串 YYYY-MM-DD。"""
    return now_bj().strftime("%Y-%m-%d")
