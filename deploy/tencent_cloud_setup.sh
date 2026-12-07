#!/usr/bin/env bash
# ⚠️ 已停用（2026-12-07）：腾讯云服务器下线，本脚本仅为历史归档，不要再执行。
#    现行架构见 README「附录 A · GitHub 无服务器部署」，定时任务已迁到 .github/workflows/collect.yml。
# ---------------------------------------------------------------------------
# 腾讯云轻量应用服务器（Ubuntu）一键环境配置。需要 root 权限：sudo bash deploy/tencent_cloud_setup.sh
# 做四件事：装 Python/cron、设北京时间、把 output 目录发布到 8080 端口、装 cron。
#
# 为什么不用 nginx：部分 Ubuntu 镜像上 nginx 的 IPv4/IPv6 双栈监听同一端口会报
# "bind() to [::]:8080 failed (98): Address already in use"，导致服务反复起不来。
# 改用 Python 标准库 http.server（systemd 托管、开机自启、崩溃自动重启），零第三方依赖、
# 同样只暴露 output 目录，对小白更不容易坏。
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [ "$(id -u)" -ne 0 ]; then
  echo "请用 sudo 运行： sudo bash $ROOT/deploy/tencent_cloud_setup.sh"
  exit 1
fi

echo "--- 1/4 安装基础软件 ---"
export DEBIAN_FRONTEND=noninteractive
apt-get update -y >/dev/null
apt-get install -y python3 python3-venv python3-pip unzip cron psmisc >/dev/null
echo "✓ 完成"

echo "--- 2/4 设置服务器时区为北京时间 ---"
timedatectl set-timezone Asia/Shanghai 2>/dev/null || ln -sf /usr/share/zoneinfo/Asia/Shanghai /etc/localtime
echo "✓ 当前时间：$(date '+%Y-%m-%d %H:%M:%S %Z')"

echo "--- 3/4 配置网页服务（只暴露 output 目录，端口 8080） ---"
# 若这台机器之前装过 nginx，先彻底停用，避免它抢占 8080 或开机自启
systemctl stop nginx >/dev/null 2>&1 || true
systemctl disable nginx >/dev/null 2>&1 || true
fuser -k 8080/tcp >/dev/null 2>&1 || true

PYBIN="$(command -v python3 || echo /usr/bin/python3)"
mkdir -p "$ROOT/output"
cat > /etc/systemd/system/popmart-web.service <<EOF
[Unit]
Description=PopMart Radar Dashboard
After=network.target

[Service]
Type=simple
WorkingDirectory=$ROOT/output
ExecStart=$PYBIN -m http.server 8080 --bind 0.0.0.0 --directory $ROOT/output
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable popmart-web >/dev/null 2>&1
systemctl restart popmart-web
if ! systemctl is-active --quiet popmart-web; then
  echo "✗ 网页服务启动失败，详细报错如下（把这段发给 WorkBuddy 即可）："
  journalctl -u popmart-web.service --no-pager -n 20
  exit 1
fi
echo "✓ 网页服务已启动，看板目录：$ROOT/output"

systemctl enable cron >/dev/null 2>&1
systemctl restart cron

echo "--- 4/4 提示 ---"
echo "✓ 环境配置完成"
echo ""
echo "  还需要你在【腾讯云控制台 → 轻量应用服务器 → 防火墙】里添加规则："
echo "  协议 TCP，端口 8080，来源 0.0.0.0/0（或只放行你自己的 IP，更安全）"
echo ""
echo "  然后浏览器访问： http://152.136.105.232:8080/dashboard.html"
echo "  机器数据接口：   http://152.136.105.232:8080/data.json"
echo ""
echo "  最后设置定时采集： bash $ROOT/scripts/setup_cron.sh"
