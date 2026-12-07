#!/usr/bin/env bash
# 一键运行。用法：bash scripts/run.sh --live  或  bash scripts/run.sh --demo
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1

PY="python3"
if [ -x "$ROOT/.venv/bin/python" ]; then PY="$ROOT/.venv/bin/python"; fi

mkdir -p logs
echo "[$(date '+%Y-%m-%d %H:%M:%S')] 开始运行： $*" >> logs/cron.log
"$PY" "$ROOT/main.py" "$@" 2>&1 | tee -a logs/cron.log
code=${PIPESTATUS[0]}
echo "[$(date '+%Y-%m-%d %H:%M:%S')] 结束，退出码 $code" >> logs/cron.log
exit "$code"
