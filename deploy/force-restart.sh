#!/usr/bin/env bash
# 强制清掉工作台进程并重启（解决 systemd restart 与旧进程抢端口）
set -u

for s in hub kframe arkgen sheet align; do
  systemctl stop "actgame-bench@$s" 2>/dev/null
done
sleep 2
# 兜底：杀掉还占着端口的残留 python
for p in 8760 8777 8778 8779 8791; do
  pid=$(ss -lntp 2>/dev/null | grep ":$p " | grep -o 'pid=[0-9]*' | head -1 | cut -d= -f2)
  if [ -n "${pid:-}" ]; then
    echo "  端口 $p 仍被 pid $pid 占用，杀掉"
    kill -9 "$pid" 2>/dev/null || true
  fi
done
sleep 2

for s in hub kframe arkgen sheet align; do
  systemctl start "actgame-bench@$s"
done
sleep 6
echo "=== 状态 ==="
for s in hub kframe arkgen sheet align; do
  printf "  %-8s %s\n" "$s" "$(systemctl is-active actgame-bench@$s)"
done
