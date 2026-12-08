#!/usr/bin/env bash
# 检查 kframe 是否在最近一段时间内重启过
set -u
PID=$(systemctl show -p MainPID --value actgame-bench@kframe)
echo "MainPID: $PID"
echo "进程已运行: $(ps -o etime= -p "$PID" 2>/dev/null | tr -d ' ')"
echo
echo "=== 最近 Started/KILL 记录 ==="
journalctl -u actgame-bench@kframe --no-pager -n 60 2>/dev/null \
  | grep -E 'Started|KILL|Failed' | tail -8
echo
echo "=== 当前状态 ==="
systemctl is-active actgame-bench@kframe
free -m | sed -n '2,3p'
echo "kframe RSS: $(ps -o rss= -p "$PID" 2>/dev/null | awk '{printf "%.0f MB", $1/1024}')"
