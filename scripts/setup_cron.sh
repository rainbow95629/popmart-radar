#!/usr/bin/env bash
# ⚠️ 已停用（2026-12-07）：定时采集已迁到 GitHub Actions（.github/workflows/collect.yml），
#    本脚本仅保留作本机离线兜底，线上不要再依赖它。
# 设置定时任务：每天 09:10 和 21:10（服务器本地时间）自动采集一次。
# 腾讯云服务器上建议先执行 deploy/tencent_cloud_setup.sh 把时区改成北京时间。
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
mkdir -p "$ROOT/logs"

LINE1="10 9 * * * cd $ROOT && bash scripts/run.sh --live"
LINE2="10 21 * * * cd $ROOT && bash scripts/run.sh --live"

if ! command -v crontab >/dev/null 2>&1; then
  echo "✗ 系统没有 crontab。腾讯云 Ubuntu 请执行：sudo apt install -y cron && sudo systemctl enable --now cron"
  exit 1
fi

( crontab -l 2>/dev/null | grep -v 'popmart-radar' ; echo "$LINE1" ; echo "$LINE2" ) | crontab -
echo "✓ 定时任务已设置："
crontab -l | grep 'popmart-radar' || true
echo ""
echo "查看运行日志： tail -f $ROOT/logs/cron.log"
echo "取消定时任务： crontab -e （删掉含 popmart-radar 的两行）"
