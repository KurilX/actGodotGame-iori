#!/usr/bin/env bash
# 验证鉴权范围：只有生图台要密钥+白名单，其余四台公开
set -u
K=$(grep -E '^WORKBENCH_KEY=' /etc/actgame/bench.env | cut -d= -f2-)

echo "=== 无密钥访问各 /api/（期望：只有 arkgen 403，其余 200）==="
for pair in "hub:/bench/api/benches" "kframe:/bench/kframe/api/config" \
            "arkgen:/bench/arkgen/api/config" "sheet:/bench/sheet/api/layout" \
            "align:/bench/align/api/manifest"; do
  name="${pair%%:*}"
  path="${pair##*:}"
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 "http://127.0.0.1$path")
  printf "  %-8s %-32s -> %s\n" "$name" "$path" "$code"
done

echo
echo "=== 生图台带正确密钥（期望 200）==="
printf "  arkgen  /bench/arkgen/api/config -> %s\n" \
  "$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 -H "X-Access-Key: $K" http://127.0.0.1/bench/arkgen/api/config)"

echo
echo "=== 页面（全部应 200，不需密钥）==="
for u in /bench/ /bench/kframe/ /bench/arkgen/ /bench/sheet/ /bench/align/; do
  printf "  %-22s -> %s\n" "$u" "$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 http://127.0.0.1$u)"
done
