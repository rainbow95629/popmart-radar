#!/usr/bin/env bash
# 一次性引导：把本仓库推送到 GitHub 上的 popmart-radar 公开仓库。
#
# 前置条件（只需做一次）：在 https://github.com/new 创建仓库
#   - Repository name: popmart-radar
#   - Public（公开，raw 地址才能免 token 读取）
#   - 不要勾选 Add a README / .gitignore / license（保持空仓库）
#
# 认证二选一：
#   A) 在当前终端执行  export GITHUB_TOKEN=ghp_你的token  然后运行本脚本
#      （token 只用于这一次 push，不写进 .git/config，脚本也不会打印它）
#   B) 已配置好 git 凭据或 SSH，则直接运行本脚本
#
# 用法：bash scripts/push_to_github.sh
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1

OWNER="${GITHUB_OWNER:-rainbow95629}"
REPO="${GITHUB_REPO:-popmart-radar}"
PLAIN_URL="https://github.com/${OWNER}/${REPO}.git"

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "✗ 当前目录不是 git 仓库，请先执行 git init 并提交。"
  exit 1
fi
if ! git rev-parse HEAD >/dev/null 2>&1; then
  echo "✗ 还没有任何提交，请先 git add -A && git commit。"
  exit 1
fi

if [ -n "${GITHUB_TOKEN:-}" ]; then
  PUSH_URL="https://x-access-token:${GITHUB_TOKEN}@github.com/${OWNER}/${REPO}.git"
  echo "· 使用环境变量中的 token 认证（不会写入 .git/config）"
else
  PUSH_URL="$PLAIN_URL"
  echo "· 未检测到 GITHUB_TOKEN，改用本机已有的 git 凭据 / SSH"
fi

if git remote get-url origin >/dev/null 2>&1; then
  git remote set-url origin "$PLAIN_URL"
else
  git remote add origin "$PLAIN_URL"
fi

echo "=== 推送分支 main -> ${OWNER}/${REPO} ==="
if ! git push "$PUSH_URL" HEAD:refs/heads/main; then
  echo ""
  echo "✗ 推送失败。最常见原因："
  echo "  1) 仓库还没创建 -> 打开 https://github.com/new 建一个空的公开仓库 ${REPO}"
  echo "  2) token 权限不足 -> 需要 repo 权限，且不能过期"
  echo "  3) 仓库名不一致 -> 可用 GITHUB_OWNER / GITHUB_REPO 环境变量覆盖"
  exit 1
fi
git branch --set-upstream-to=origin/main main >/dev/null 2>&1 || true

echo ""
echo "✓ 推送完成。接下来："
echo "  1) 仓库 Actions 页点一次 Run workflow（推送本身通常也会自动触发一次）"
echo "  2) 数据接口： https://raw.githubusercontent.com/${OWNER}/${REPO}/main/output/data.json"
echo "  3) 看板：     https://${OWNER}.github.io/${REPO}/dashboard.html"
echo "     （Pages 首次需在 Settings -> Pages -> Source 选 gh-pages / (root)）"
echo "  4) 把 WorkBuddy 每日自动化的两个地址换成上面的 raw 地址，触发时间调到 09:40 之后"
