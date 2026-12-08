#!/usr/bin/env bash
# 只读巡检：服务器与服务状态
set -u
echo "=== 系统 ==="
uptime
free -m | sed -n '2,3p'
echo
echo "=== 服务 ==="
for s in hub kframe arkgen sheet align; do
  printf "  %-8s %s\n" "$s" "$(systemctl is-active "actgame-bench@$s")"
done
echo
echo "=== kframe 内存限制与占用 ==="
systemctl show -p MemoryMax -p MemoryHigh -p MemoryCurrent actgame-bench@kframe
echo
echo "=== kframe 进程 ==="
ps -eo pid,etime,rss,cmd | grep video_kframe_server | grep -v grep
echo
echo "=== 最近重启 ==="
journalctl -u actgame-bench@kframe --no-pager -n 20 2>/dev/null | grep -E 'Started|KILL|oom|Failed' | tail -5
