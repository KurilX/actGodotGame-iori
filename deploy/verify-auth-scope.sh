#!/usr/bin/env bash
# 验证鉴权范围：配了密钥时，所有 /api/* 无 key 一律 403；静态页面公开
set -u
K=$(grep -E '^WORKBENCH_KEY=' /etc/actgame/bench.env | cut -d= -f2-)

echo "=== 无密钥访问各 /api/（期望：全部 403）==="
for pair in "hub:/bench/api/benches" "kframe:/bench/kframe/api/config" \
            "arkgen:/bench/arkgen/api/config" "sheet:/bench/sheet/api/layout" \
            "align:/bench/align/api/manifest"; do
  name="${pair%%:*}"
  path="${pair##*:}"
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 "http://127.0.0.1$path")
  printf "  %-8s %-32s -> %s\n" "$name" "$path" "$code"
done

echo
echo "=== 带正确密钥（期望 200）==="
for pair in "hub:/bench/api/benches" "kframe:/bench/kframe/api/config" \
            "arkgen:/bench/arkgen/api/config" "sheet:/bench/sheet/api/layout" \
            "align:/bench/align/api/manifest"; do
  name="${pair%%:*}"
  path="${pair##*:}"
  printf "  %-8s %-32s -> %s\n" "$name" "$path" \
    "$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 -H "X-Access-Key: $K" "http://127.0.0.1$path")"
done

echo
echo "=== 页面（全部应 200，不需密钥）==="
for u in /bench/ /bench/kframe/ /bench/arkgen/ /bench/sheet/ /bench/align/; do
  printf "  %-22s -> %s\n" "$u" "$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 http://127.0.0.1$u)"
done
