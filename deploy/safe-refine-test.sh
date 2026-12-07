#!/usr/bin/env bash
# 安全的单帧精修验证（挑未缓存的帧，确保真的跑推理）
set -u

MAXLOAD=1.2
load=$(awk '{print $1}' /proc/loadavg)
echo "当前 load: $load (阈值 $MAXLOAD)"
if awk "BEGIN{exit !($load > $MAXLOAD)}"; then
  echo "  负载过高，放弃，避免拖死机器"; exit 1
fi

cd /opt/actgame/tools
echo "线程数: $(/usr/bin/python3.11 -c 'import video_matte as v; print(v._thread_count())')"

timeout 180 /usr/bin/python3.11 - <<'PY'
import json
import time
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:8779"

def get(p):
    return json.loads(urllib.request.urlopen(BASE + p, timeout=30).read())

cfg = get("/api/config")
video = cfg["videos"][0]["path"]
q = urllib.parse.quote(video)

st = get("/api/refine-status?path=" + q)
done = {int(k) for k in (st.get("frames") or {})}
print(f"  已精修 {len(done)} 帧")
target = next(n for n in range(1, 40) if n not in done)
print(f"  挑选未缓存帧: #{target}")

req = urllib.request.Request(
    BASE + "/api/model-job",
    data=json.dumps({"video": video, "frames": [target],
                     "opts": {"engine": "rmbg"}}).encode(),
    headers={"Content-Type": "application/json"}, method="POST")
r = json.loads(urllib.request.urlopen(req, timeout=60).read())
print("  排队:", {k: r.get(k) for k in ("queued", "total", "engine")})

t0 = time.time()
for _ in range(80):
    time.sleep(2)
    s = get("/api/model-status")
    if not s.get("running"):
        break
el = time.time() - t0
print(f"  done={s.get('done')} error={s.get('error')} 单帧耗时={el:.1f}s")

after = get("/api/refine-status?path=" + q)
print(f"  精修后共 {after.get('count')} 帧 {after.get('by_engine')}")
assert s.get("error") is None, s.get("error")
assert after.get("count", 0) > len(done), "帧数没增长"
print("  [OK] 真推理成功")
PY
rc=$?

echo
awk '{print "  测试后 load:", $1, $2, $3}' /proc/loadavg
exit $rc
