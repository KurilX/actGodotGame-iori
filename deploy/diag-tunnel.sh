#!/usr/bin/env bash
# 检查 cloudflared 隧道健康状况
set -u
echo "=== cloudflared 进程 ==="
ps -eo pid,etime,pcpu,rss,cmd | grep 'cloudflared tunnel' | grep -v grep

echo
echo "=== 到边缘的连接数 ==="
ss -tnp 2>/dev/null | grep cloudflared | wc -l

echo
echo "=== 最近 10 条 ingress 错误 ==="
grep -E 'ERR' /opt/movie/logs/tunnel.log 2>/dev/null | tail -4

echo
echo "=== 本地源站自检 ==="
for p in 80 8760 8779; do
  printf "  :%-5s %s\n" "$p" "$(curl -s -o /dev/null -w '%{http_code}' --max-time 4 http://127.0.0.1:$p/ 2>/dev/null || echo ERR)"
done

echo
echo "=== 系统负载 ==="
awk '{print "  load:", $1, $2, $3}' /proc/loadavg
free -m | sed -n 2p
