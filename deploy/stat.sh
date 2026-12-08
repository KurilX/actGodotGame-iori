#!/usr/bin/env bash
# 轻量状态：load / 内存 / 服务
set -u
echo "load: $(awk '{print $1, $2, $3}' /proc/loadavg)"
free -m | sed -n '2,3p'
for s in hub kframe arkgen sheet align; do
  printf "  %-8s %s\n" "$s" "$(systemctl is-active "actgame-bench@$s")"
done
echo "kframe RSS: $(ps -o rss= -p "$(systemctl show -p MainPID --value actgame-bench@kframe)" 2>/dev/null | awk '{printf "%.0f MB", $1/1024}')"
