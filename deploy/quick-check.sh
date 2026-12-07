#!/usr/bin/env bash
# 服务器端可达性快查
set -u
echo "=== nginx ==="
systemctl is-active nginx
echo "=== /bench/ 各页 ==="
for u in /bench/health /bench/ /bench/kframe/ /bench/arkgen/ /bench/sheet/ /bench/align/; do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 8 "http://127.0.0.1$u")
  printf "  %-20s -> %s\n" "$u" "$code"
done
echo "=== 服务 ==="
for s in hub kframe arkgen sheet align; do
  printf "  %-8s %s\n" "$s" "$(systemctl is-active actgame-bench@$s)"
done
