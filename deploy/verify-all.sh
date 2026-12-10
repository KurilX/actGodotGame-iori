#!/usr/bin/env bash
# 部署后完整验收：页面 / 鉴权 / 白名单 / 数据 / 服务
set -u

K=$(grep -E '^WORKBENCH_KEY=' /etc/actgame/bench.env | cut -d= -f2-)
ALLOW=$(grep -E '^WORKBENCH_ALLOW_IPS=' /etc/actgame/bench.env | cut -d= -f2-)
PASS=0; FAIL=0
chk() { # $1=名称 $2=实际 $3=期望
  if [ "$2" = "$3" ]; then PASS=$((PASS+1)); printf "  \033[32m✓\033[0m %-46s %s\n" "$1" "$2"
  else FAIL=$((FAIL+1)); printf "  \033[31m✗\033[0m %-46s %s (期望 %s)\n" "$1" "$2" "$3"; fi
}

echo "=== 1. 服务进程 ==="
for s in hub kframe arkgen sheet align; do
  chk "actgame-bench@$s" "$(systemctl is-active actgame-bench@$s)" "active"
done

echo
echo "=== 2. 页面可达 ==="
for u in /bench/health /bench/ /bench/kframe/ /bench/arkgen/ /bench/sheet/ /bench/align/; do
  chk "GET $u" "$(curl -s -o /dev/null -w '%{http_code}' --max-time 8 http://127.0.0.1$u)" "200"
done

echo
echo "=== 3. 鉴权范围：配了密钥，所有 /api/* 无 key 都应 403（页面公开）==="
for u in /bench/api/benches /bench/kframe/api/config /bench/sheet/api/layout /bench/align/api/manifest; do
  chk "无key(应拦) $u" "$(curl -s -o /dev/null -w '%{http_code}' --max-time 8 http://127.0.0.1$u)" "403"
done
chk "无key(应拦) /bench/arkgen/api/config" \
  "$(curl -s -o /dev/null -w '%{http_code}' --max-time 8 http://127.0.0.1/bench/arkgen/api/config)" "403"

echo
echo "=== 4. 鉴权：错误密钥应 403 ==="
for u in /bench/api/benches /bench/kframe/api/config /bench/arkgen/api/config; do
  chk "错key $u" \
    "$(curl -s -o /dev/null -w '%{http_code}' --max-time 8 -H 'X-Access-Key: wrong' http://127.0.0.1$u)" "403"
done

echo
echo "=== 5. 鉴权：正确密钥应 200 ==="
for u in /bench/api/benches /bench/kframe/api/config /bench/arkgen/api/config; do
  chk "带key $u" \
    "$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 -H "X-Access-Key: $K" http://127.0.0.1$u)" "200"
done

echo
echo "=== 6. 白名单：伪造 XFF 到外部 IP 访问生图应 403 ==="
chk "XFF=8.8.8.8 直连 8791" \
  "$(curl -s -o /dev/null -w '%{http_code}' --max-time 8 -H 'X-Forwarded-For: 8.8.8.8' -H "X-Access-Key: $K" http://127.0.0.1:8791/api/config)" "403"

echo
echo "=== 7. 业务数据（用 python 解析 JSON，不用 grep 猜）==="
python3 - "$K" <<'PY'
import json, sys, urllib.request

key = sys.argv[1]
BASE = "http://127.0.0.1"

def get(path):
    req = urllib.request.Request(BASE + path, headers={"X-Access-Key": key})
    return json.loads(urllib.request.urlopen(req, timeout=15).read())

ok = fail = 0

def chk(name, got, want):
    global ok, fail
    if got == want:
        ok += 1
        print(f"  \033[32m✓\033[0m {name:<40} {got}")
    else:
        fail += 1
        print(f"  \033[31m✗\033[0m {name:<40} {got} (期望 {want})")

cfg = get("/bench/kframe/api/config")
chk("K帧视频数", len(cfg.get("videos") or []), 1)

man = get("/bench/align/api/manifest")
anims = man.get("animations") or {}
total = sum(len(v) for v in anims.values())
chk("帧对齐动画数", len(anims), 13)
chk("帧对齐帧总数>0", total > 0, True)

acfg = get("/bench/arkgen/api/config")
chk("生图 Key 已配置", bool(acfg.get("key_present")), True)
chk("生图模型数>0", len(acfg.get("models") or []) > 0, True)

led = get("/bench/arkgen/api/ledger")
chk("生图台账条数>0", (led.get("total") or 0) > 0, True)

lay = get("/bench/sheet/api/layout")
chk("帧表有分组", len(lay.get("groups") or []) > 0, True)

print(f"\n  业务数据：通过 {ok}，失败 {fail}")
sys.exit(1 if fail else 0)
PY
RC=$?

echo
echo "=== 8. 模型文件 ==="
for m in isnetis.onnx rmbg14.onnx; do
  [ -f "/opt/actgame/tools/vendor/models/$m" ] && chk "模型 $m" "存在" "存在"
done

echo
echo "================================"
printf "基础检查：通过 %d 项，失败 %d 项\n" "$PASS" "$FAIL"
if [ "$FAIL" -eq 0 ] && [ "$RC" -eq 0 ]; then
  echo "全部通过"
else
  echo "有失败项"
  exit 1
fi
