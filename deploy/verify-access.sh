#!/usr/bin/env bash
# 服务器端权限验收：白名单 + 密钥的组合是否按预期工作
set -u

K=$(grep -E '^WORKBENCH_KEY=' /etc/actgame/bench.env | cut -d= -f2-)
ALLOW=$(grep -E '^WORKBENCH_ALLOW_IPS=' /etc/actgame/bench.env | cut -d= -f2-)

echo "=== 服务状态 ==="
for s in hub kframe arkgen sheet align; do
  echo "  actgame-bench@$s: $(systemctl is-active "actgame-bench@$s")"
done

echo
echo "=== 配置 ==="
echo "  白名单: $ALLOW"
echo "  密钥  : ${K:0:6}... (${#K} 字符)"

req() {
  # $1=描述 $2=路径 $3...=额外 header
  local desc="$1"; shift
  local path="$1"; shift
  local extra=()
  for h in "$@"; do extra+=(-H "$h"); done
  local code
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 "${extra[@]}" "http://127.0.0.1$path")
  printf "  %-42s -> %s\n" "$desc" "$code"
}

echo
echo "=== 无密钥（只有 arkgen 应 403；四台公开台应 200）==="
req "GET /bench/arkgen/api/config 无key（应403）" "/bench/arkgen/api/config"
req "GET /bench/api/benches 无key（应200）" "/bench/api/benches"
req "GET /bench/kframe/api/config 无key（应200）" "/bench/kframe/api/config"

echo
echo "=== 生图台带正确密钥（回环 IP 白名单自动放行，应 200）==="
req "GET /bench/arkgen/api/config +key" "/bench/arkgen/api/config" "X-Access-Key: $K"

echo
echo "=== 生图台带错误密钥（应 403）==="
req "GET /bench/arkgen/api/config 错key" "/bench/arkgen/api/config" "X-Access-Key: wrong-key"

echo
echo "=== 直连后端端口（绕过 nginx）==="
code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 8 \
  -H "X-Forwarded-For: 8.8.8.8" -H "X-Access-Key: $K" \
  "http://127.0.0.1:8791/api/config")
echo "  8791 直连 +key +XFF=8.8.8.8 -> $code （应为 403，说明白名单真的在拦）"

code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 8 \
  -H "X-Forwarded-For: 8.8.8.8" \
  "http://127.0.0.1:8760/api/benches")
echo "  8760 直连 +XFF=8.8.8.8 无key -> $code （应为 200，hub 不设防）"
