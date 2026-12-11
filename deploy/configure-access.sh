#!/usr/bin/env bash
# 写入生产环境的白名单与密钥（在服务器上执行）
#
# ⚠️ 本脚本**整体重写** bench.env 的白名单（替换而不是追加），并重启全部服务。
#    日常「加一个 IP」请用 ensure-allow-ip.sh（合并式，不碰其他配置）：
#        bash /opt/actgame/deploy/ensure-allow-ip.sh 1.2.3.4
#    只有想一次性换掉整个白名单时才用本脚本。
#
# 用法：
#   configure-access.sh '<开发机出口IP>' ['<可选的自定义密钥>']
#
# 不传密钥则保留 bench.env 里现有的那个。
# 白名单只对 arkgen（烧钱的生图台）生效，其余四台不设门。
set -euo pipefail

ENV_FILE=/etc/actgame/bench.env
ALLOW_IP="${1:-}"
NEW_KEY="${2:-}"

if [ -z "$ALLOW_IP" ]; then
  echo "用法: $0 '<IP或CIDR>[,<IP2>]' ['<key>']" >&2
  exit 1
fi

[ -f "$ENV_FILE" ] || { echo "缺少 $ENV_FILE，先跑 install.sh" >&2; exit 1; }

# 保留原密钥
CUR_KEY=$(grep -E '^WORKBENCH_KEY=' "$ENV_FILE" | cut -d= -f2- || true)
[ -n "$NEW_KEY" ] && CUR_KEY="$NEW_KEY"

cat > "$ENV_FILE" <<EOF
# actGame 工作台运行环境（systemd EnvironmentFile）
# 改完执行：systemctl restart 'actgame-bench@*'

# 访问密钥。留空 = 不校验密钥（公网上等于不设防）。
WORKBENCH_KEY=$CUR_KEY

# IP 白名单：逗号分隔，支持 CIDR。留空 = 不限制来源 IP。
# 本机回环（127.0.0.1）永远放行，不用写。
WORKBENCH_ALLOW_IPS=$ALLOW_IP

# 服务器部署：卡片链接走 /bench/<id>/ 子路径
WORKBENCH_PUBLIC=1

# 允许跨域的来源（GitHub Pages 版要打到服务器，属跨域）
WORKBENCH_CORS_ORIGINS=https://kurilx.github.io
EOF
chmod 600 "$ENV_FILE"

echo "已写入 $ENV_FILE"
echo "  白名单: $ALLOW_IP"
echo "  密钥  : $CUR_KEY"

for s in hub kframe arkgen sheet align; do
  systemctl restart "actgame-bench@$s"
done
sleep 3
for s in hub kframe arkgen sheet align; do
  printf "  actgame-bench@%-8s %s\n" "$s" "$(systemctl is-active "actgame-bench@$s")"
done
