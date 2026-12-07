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
echo "=== 无密钥（应 403）==="
req "GET /bench/api/benches 无key" "/bench/api/benches"
req "GET /bench/kframe/api/config 无key" "/bench/kframe/api/config"

echo
echo "=== 带正确密钥（回环 IP 白名单自动放行，应 200）==="
req "GET /bench/api/benches +key" "/bench/api/benches" "X-Access-Key: $K"
req "GET /bench/kframe/api/config +key" "/bench/kframe/api/config" "X-Access-Key: $K"
req "GET /bench/arkgen/api/config +key" "/bench/arkgen/api/config" "X-Access-Key: $K"

echo
echo "=== 带错误密钥（应 403）==="
req "GET /bench/api/benches 错key" "/bench/api/benches" "X-Access-Key: wrong-key"

echo
echo "=== XFF 伪造（nginx 会覆盖 XFF，所以这里测的是直连服务端口）==="
req "直连 8760 +key +XFF外部IP" "/bench/api/benches" "X-Access-Key: $K" "X-Forwarded-For: 8.8.8.8"

echo
echo "=== 直连后端端口（绕过 nginx，模拟外部 IP 不可达）==="
code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 8 \
  -H "X-Forwarded-For: 8.8.8.8" -H "X-Access-Key: $K" \
  "http://127.0.0.1:8760/api/benches")
echo "  8760 直连 +key +XFF=8.8.8.8 -> $code （应为 403，说明白名单真的在拦）"

code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 8 \
  -H "X-Forwarded-For: $ALLOW" -H "X-Access-Key: $K" \
  "http://127.0.0.1:8760/api/benches")
echo "  8760 直连 +key +XFF=$ALLOW -> $code （应为 200）"
