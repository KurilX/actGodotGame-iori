#!/usr/bin/env bash
# 在服务器上跑的验证脚本（用 SSH heredoc 执行，避免引号地狱）
set -u
echo "=== 页面 ==="
for u in /bench/health /bench/ /bench/kframe/ /bench/arkgen/ /bench/sheet/ /bench/align/; do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 8 "http://127.0.0.1$u")
  printf "  %-24s -> %s\n" "$u" "$code"
done
echo "=== API 无密钥（应 403 或带 key 才 200）==="
for u in /bench/api/benches /bench/kframe/api/config /bench/arkgen/api/config /bench/sheet/api/layout /bench/align/api/manifest; do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 8 "http://127.0.0.1$u")
  printf "  %-30s -> %s\n" "$u" "$code"
done
echo "=== 各服务 ==="
for s in hub kframe arkgen sheet align; do
  printf "  actgame-bench@%-8s %s\n" "$s" "$(systemctl is-active actgame-bench@$s)"
done
