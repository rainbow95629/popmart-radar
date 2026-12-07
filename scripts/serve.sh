#!/usr/bin/env bash
# 本地/远程预览看板：启动后浏览器访问 http://127.0.0.1:8080/dashboard.html
# 按 Ctrl + C 停止。若只是自己看，直接双击 output/dashboard.html 更简单，不用本脚本。
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1
PORT="${1:-8080}"
echo "看板地址： http://127.0.0.1:$PORT/dashboard.html"
echo "数据接口： http://127.0.0.1:$PORT/data.json"
echo "按 Ctrl + C 停止"
exec python3 -m http.server "$PORT" --directory "$ROOT/output"
