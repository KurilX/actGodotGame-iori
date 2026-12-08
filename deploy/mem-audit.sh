#!/usr/bin/env bash
# 谁在吃内存
set -u
echo "=== 总览 ==="
free -m
echo
echo "=== Top 10 RSS ==="
ps -eo rss,pid,comm --sort=-rss | head -11 | awk 'NR==1{print "  RSS_MB  PID  CMD"} NR>1{printf "  %6.0f  %s  %s\n", $1/1024, $2, $3}'
echo
echo "=== 各 systemd 服务内存 ==="
systemctl list-units --type=service --state=running --no-pager --no-legend 2>/dev/null | awk '{print $1}' | while read -r u; do
  m=$(systemctl show -p MemoryCurrent --value "$u" 2>/dev/null)
  case "$m" in ''|'[not set]'|0) continue;; esac
  mb=$((m / 1048576))
  [ "$mb" -gt 50 ] && printf "  %5d MB  %s\n" "$mb" "$u"
done | sort -rn | head -8
echo
echo "=== swap 使用者 ==="
for f in /proc/[0-9]*/status; do
  pid=${f#/proc/}; pid=${pid%/status}
  sw=$(awk '/^VmSwap:/{print $2}' "$f" 2>/dev/null)
  [ -n "${sw:-}" ] && [ "$sw" -gt 20000 ] && printf "  %5.0f MB  %s %s\n" "$((sw/1024))" "$pid" "$(cat /proc/$pid/comm 2>/dev/null)"
done | sort -rn | head -8
