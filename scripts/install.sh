#!/usr/bin/env bash
# 一键安装 / 初始化。在你的电脑或腾讯云服务器上都可以跑。
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1

echo "=============================================="
echo " 泡泡玛特社媒热度雷达 · 一键安装"
echo " 项目目录：$ROOT"
echo "=============================================="

if ! command -v python3 >/dev/null 2>&1; then
  echo "✗ 没找到 python3。腾讯云 Ubuntu 请执行：sudo apt install -y python3 python3-venv"
  exit 1
fi
echo "✓ Python: $(python3 --version 2>&1)"

# 虚拟环境（可选；建不成功也不影响，直接退回系统 Python）
PY="python3"
if python3 -m venv .venv >/dev/null 2>&1; then
  if [ -x ".venv/bin/python" ]; then PY="$ROOT/.venv/bin/python"; fi
  echo "✓ 已创建独立运行环境 .venv"
else
  echo "· 未能创建虚拟环境，改用系统 Python（不影响使用）"
fi

# 说明：核心功能零第三方依赖，安装过程全程不联网，避免卡在 pip 上。
# jieba 只是可选的长尾词增强，装不装都能跑；想装可事后单独执行：
#   .venv/bin/python -m pip install jieba
echo "· 采用零依赖模式（内置词典分词），安装过程不联网，不会卡住"

echo ""
echo "--- 初始化数据库 ---"
"$PY" main.py --init || exit 1

echo ""
echo "--- 环境体检 ---"
"$PY" main.py --validate || echo "· 体检有提示项，请阅读上方说明（不一定影响使用）"

echo ""
echo "--- 用演示数据完整跑一遍（验证程序能跑） ---"
"$PY" main.py --demo || exit 1

echo ""
echo "=============================================="
echo "✓ 安装完成！"
echo ""
echo "  现在可以打开这个文件看效果（双击即可）："
echo "  $ROOT/output/dashboard.html"
echo ""
echo "  切换到真实数据："
echo "  cd $ROOT && bash scripts/run.sh --live"
echo ""
echo "  设置每天自动跑："
echo "  cd $ROOT && bash scripts/setup_cron.sh"
echo "=============================================="
