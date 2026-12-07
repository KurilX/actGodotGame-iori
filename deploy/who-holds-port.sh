#!/usr/bin/env bash
# 排查端口到底被谁占着（含 systemd 之外的东西）
set -u
echo "=== ss 全部监听 ==="
ss -lntp 2>/dev/null | grep -E ':(8760|8777|8778|8779|8791)\b' || echo "  无"

echo
echo "=== systemd 单元状态 ==="
for s in hub kframe arkgen sheet align; do
  printf "  %-8s %s\n" "$s" "$(systemctl is-active actgame-bench@$s)"
done

echo
echo "=== 所有 actgame python 进程 ==="
ps -ef | grep -E 'actgame.*\.py' | grep -v grep || echo "  无"

echo
echo "=== 每个端口重复计数 ==="
for p in 8760 8777 8778 8779 8791; do
  n=$(ss -lntp 2>/dev/null | grep -cE ":$p ")
  echo "  端口 $p: $n 个监听"
done
