#!/usr/bin/env bash
# 把 IP 合并进 WORKBENCH_ALLOW_IPS（保留已有项，不覆盖密钥、不重写整个文件）
#
# 用法（在服务器上执行）：
#   ensure-allow-ip.sh 120.229.67.113
#   ensure-allow-ip.sh 120.229.67.113 1.2.3.4/32
#
# 只作用于烧钱的工作台（arkgen 生图）；其余四台 required=False 不读白名单。
# 本机回环 127.0.0.1 永远放行，不用写进来。
set -euo pipefail

ENV_FILE=/etc/actgame/bench.env
[ -f "$ENV_FILE" ] || { echo "缺少 $ENV_FILE，先跑 install.sh" >&2; exit 1; }
[ $# -ge 1 ] || { echo "用法: $0 <IP|CIDR> [更多...]" >&2; exit 1; }

# 现有条目
CUR=$(grep -E '^WORKBENCH_ALLOW_IPS=' "$ENV_FILE" | cut -d= -f2- || true)
# 逗号/分号/空格都当分隔符，逐项去重追加
MERGED="$CUR"
for want in "$@"; do
  want=$(echo "$want" | tr -d ' ')
  [ -n "$want" ] || continue
  if echo ",${MERGED// /}," | grep -Fq ",$want,"; then
    echo "  已存在: $want"
    continue
  fi
  if [ -z "$(echo "$MERGED" | tr -d ' ,;')" ]; then
    MERGED="$want"
  else
    MERGED="${MERGED},${want}"
  fi
  echo "  已添加: $want"
done

# 只改这一行，其余内容（密钥、CORS、PUBLIC）原样保留
if grep -qE '^WORKBENCH_ALLOW_IPS=' "$ENV_FILE"; then
  sed -i "s|^WORKBENCH_ALLOW_IPS=.*|WORKBENCH_ALLOW_IPS=$MERGED|" "$ENV_FILE"
else
  printf 'WORKBENCH_ALLOW_IPS=%s\n' "$MERGED" >> "$ENV_FILE"
fi

echo "  当前白名单: $MERGED"

# 只有 arkgen 会读白名单；重启它（以及顺手重启别的不影响）
systemctl restart actgame-bench@arkgen 2>/dev/null || true
sleep 2
printf '  actgame-bench@arkgen %s\n' "$(systemctl is-active actgame-bench@arkgen)"
