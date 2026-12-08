#!/usr/bin/env bash
# 单帧精修 + 峰值内存监控（验证省内存模式是否防住 OOM）
set -u

MAXLOAD=1.2
load=$(awk '{print $1}' /proc/loadavg)
echo "load: $load (阈值 $MAXLOAD)"
if awk "BEGIN{exit !($load > $MAXLOAD)}"; then
  echo "  负载过高，放弃"; exit 1
fi

KF_PID=$(systemctl show -p MainPID --value actgame-bench@kframe 2>/dev/null)
rss() { ps -o rss= -p "$KF_PID" 2>/dev/null | awk '{printf "%.0f", $1/1024}'; }

echo "=== 测试前 ==="
free -m | sed -n '2,3p'
echo "  kframe RSS: $(rss) MB"

# 后台采样峰值
PEAK=0
( while kill -0 "$KF_PID" 2>/dev/null; do
    v=$(ps -o rss= -p "$KF_PID" 2>/dev/null | tr -d ' ')
    [ -n "$v" ] && [ "$v" -gt "$PEAK" ] 2>/dev/null && PEAK=$v
    echo "$v" > /tmp/kf_peak
    sleep 1
  done ) &
SAMPLER=$!

timeout 200 /usr/bin/python3.11 - <<'PY'
import json, time, urllib.parse, urllib.request
BASE = "http://127.0.0.1:8779"
def get(p):
    try:
        return json.loads(urllib.request.urlopen(BASE + p, timeout=20).read())
    except Exception as e:
        return {"__err": str(e)[:40]}

video = get("/api/config")["videos"][0]["path"]
q = urllib.parse.quote(video)
st = get("/api/refine-status?path=" + q + "&engine=rmbg&tol=16&chroma=12&soft=1&trim=0&scale=1")
known = {int(k) for k in (st.get("frames") or {})}
target = next(n for n in range(1, 108) if n not in known)
print(f"  目标帧 #{target}")

req = urllib.request.Request(
    BASE + "/api/model-job",
    data=json.dumps({"video": video, "frames": [target],
                     "opts": {"engine": "rmbg"}}).encode(),
    headers={"Content-Type": "application/json"}, method="POST")
print("  ", json.loads(urllib.request.urlopen(req, timeout=60).read()))

t0 = time.time()
last = None
for _ in range(80):
    time.sleep(2)
    s = get("/api/model-status")
    if "__err" in s:
        print(f"  状态查询失败: {s['__err']}")
        continue
    last = s
    if not s.get("running"):
        break
if last:
    print(f"  done={last.get('done')} error={last.get('error')} 耗时={time.time()-t0:.1f}s")
PY
rc=$?

kill "$SAMPLER" 2>/dev/null || true
echo "=== 测试后 ==="
free -m | sed -n '2,3p'
echo "  kframe RSS: $(rss) MB"
[ -f /tmp/kf_peak ] && echo "  峰值 RSS: $(awk '{printf "%.0f", $1/1024}' /tmp/kf_peak) MB"
echo "  服务状态: $(systemctl is-active actgame-bench@kframe)"
exit $rc
