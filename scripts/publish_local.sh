#!/usr/bin/env bash
# 本机一键发布（境内网络兜底通道）
#
# 用途：GitHub Actions 的出口 IP 在境外，B站偶发风控导致当天采集为 0 时，
#       在自己的 Mac 上用境内网络补跑一次，并把结果推到同一个仓库。
# 流程：恢复历史 -> 真实采集 -> 发布门禁 -> 导出历史 -> commit & push
# 门禁不通过时什么都不推，公开地址保留上一期，绝不用历史数据假装今日数据。
#
# 用法：bash scripts/publish_local.sh
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1

PY="python3"
if [ -x "$ROOT/.venv/bin/python" ]; then PY="$ROOT/.venv/bin/python"; fi

echo "=== 1/5 恢复历史快照到 SQLite ==="
"$PY" scripts/history_sync.py --restore || exit 1

echo "=== 2/5 真实采集 + 生成看板 / 简报 / data.json ==="
"$PY" main.py --live || echo "· 采集进程返回非零，交给下一步门禁判定"

echo "=== 3/5 发布前门禁 ==="
if ! "$PY" scripts/check_output.py; then
  echo "✗ 门禁未通过：本次不导出、不推送。请查看 logs/ 下的运行日志。"
  exit 1
fi

echo "=== 4/5 导出历史快照 ==="
"$PY" scripts/history_sync.py --export || exit 1

echo "=== 5/5 提交并推送到 GitHub ==="
if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "✗ 当前目录不是 git 仓库：请先 git clone 本仓库后再运行本脚本。"
  exit 1
fi
git add output/ data/history.jsonl
if git diff --cached --quiet; then
  echo "· 产出与快照均无变化，跳过提交"
else
  git commit -m "chore(radar): $(date '+%Y-%m-%d %H:%M') 本机补采" || exit 1
  git push || { echo "✗ push 失败：请确认 remote 与凭据已配置"; exit 1; }
fi

echo "✓ 完成。稍等片刻即可从 raw / Pages 地址读到本次产出。"
