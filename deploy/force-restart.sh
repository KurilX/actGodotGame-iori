#!/usr/bin/env bash
# 彻底重启：处理 systemd 端口竞争（旧进程未退干净 → Address already in use）
#
# 背景：`systemctl restart` 只发 SIGTERM 就立刻拉新进程，而 Python 进程
# 收到 SIGTERM 后还要跑完解释器收尾；TCP 端口在旧进程完全退出前仍被占用，
# 新进程 bind 失败 → exit 1 → systemd 每 3 秒重试一次，看起来是 activating。
# 这里改成 stop → 等端口真的空出来 → kill 残留 → start，并校验结果。
set -u

PORTS=(8760 8777 8778 8779 8791)
SERVICES=(hub kframe arkgen sheet align)

say() { printf '\033[1;36m== %s ==\033[0m\n' "$*"; }

port_holder() {   # 打印占用该端口的 pid（没有则空）
  ss -lntp 2>/dev/null | grep -E ":$1 " | grep -o 'pid=[0-9]*' | head -1 | cut -d= -f2
}

say "停止服务"
for s in "${SERVICES[@]}"; do systemctl stop "actgame-bench@$s" 2>/dev/null; done

say "等待端口释放（最多 15 秒）"
for i in $(seq 1 15); do
  busy=0
  for p in "${PORTS[@]}"; do [ -n "$(port_holder "$p")" ] && busy=$((busy+1)); done
  if [ "$busy" -eq 0 ]; then echo "  端口已全部释放（${i}s）"; break; fi
  sleep 1
done

say "强制清理残留"
for p in "${PORTS[@]}"; do
  pid=$(port_holder "$p")
  if [ -n "${pid:-}" ]; then
    echo "  端口 $p 仍被 pid $pid 占用 → kill -9"
    kill -9 "$pid" 2>/dev/null || true
  fi
done
sleep 2

say "启动服务"
for s in "${SERVICES[@]}"; do
  systemctl reset-failed "actgame-bench@$s" 2>/dev/null || true
  systemctl start "actgame-bench@$s"
done

say "等待就绪（最多 20 秒）"
ok=0
for i in $(seq 1 20); do
  sleep 1
  ok=0
  for s in "${SERVICES[@]}"; do
    [ "$(systemctl is-active "actgame-bench@$s")" = "active" ] && ok=$((ok+1))
  done
  [ "$ok" -eq "${#SERVICES[@]}" ] && break
done

say "结果"
fail=0
for s in "${SERVICES[@]}"; do
  st=$(systemctl is-active "actgame-bench@$s")
  if [ "$st" = "active" ]; then
    printf "  \033[32m✓\033[0m %-8s %s\n" "$s" "$st"
  else
    printf "  \033[31m✗\033[0m %-8s %s\n" "$s" "$st"
    echo "    ---- 日志尾部 ----"
    tail -5 "/var/log/actgame/$s.log" 2>/dev/null | sed 's/^/    /'
    fail=$((fail+1))
  fi
done

[ "$fail" -eq 0 ] && echo "全部就绪" || exit 1
