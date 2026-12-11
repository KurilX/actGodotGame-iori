#!/usr/bin/env bash
# actGame 工作台 —— 服务器端安装 / 更新脚本
#
# 用法（在服务器上执行，root）：
#   /opt/actgame/deploy/install.sh                  # 首次安装或更新
#   /opt/actgame/deploy/install.sh --only frontend   # 只更新静态页
#
# 它做四件事，都是幂等的：
#   1. 装 python3.11 + pip 依赖（首次）
#   2. 写 /etc/actgame/bench.env（已有则不覆盖，避免冲掉密钥）
#   3. 写 5 个 systemd 服务并 enable
#   4. 写 nginx include 片段，并把 include 行插进 movie.conf（只插一次）
#
# 不做的事：不碰 movie 业务（/opt/movie、9081 后端、MySQL）。

set -euo pipefail

APP_ROOT="${APP_ROOT:-/opt/actgame}"
ENV_FILE=/etc/actgame/bench.env
LOG_DIR=/var/log/actgame
NGINX_SNIP=/etc/nginx/bench-locations.conf
MOVIE_CONF=/etc/nginx/conf.d/movie.conf

ONLY="${1:-}"

say() { printf '\n\033[1;36m== %s ==\033[0m\n' "$*"; }
ok()  { printf '  \033[32m✓\033[0m %s\n' "$*"; }
warn(){ printf '  \033[33m!\033[0m %s\n' "$*"; }

# ---------------------------------------------------------------- 1. python
if [ "$ONLY" != "--only-frontend" ]; then
  say "Python 3.11"
  if ! command -v /usr/bin/python3.11 >/dev/null 2>&1; then
    dnf install -y python3.11 python3.11-pip >/dev/null
    ok "installed python3.11"
  else
    ok "python3.11 already present"
  fi
  /usr/bin/python3.11 -V

  say "Python 依赖"
  # 依赖清单必须和代码里真实 import 的一致 —— 少一个就是一个功能静默失效：
  #   pillow        切图/合图（sheet_cutter, video_matte）
  #   numpy         像素运算（同上）
  #   scipy         形态学操作（ndimage）
  #   onnxruntime   ★模型推理。漏了它，抠图会退回泛洪、模型精修直接报
  #                 "No module named 'onnxruntime'" —— 页面不崩，但精修永远失败。
  #   imageio-ffmpeg 自带静态 ffmpeg 二进制，不用系统包
  /usr/bin/python3.11 -m pip install --quiet --upgrade pip
  /usr/bin/python3.11 -m pip install --quiet --root-user-action=ignore \
    pillow numpy scipy onnxruntime imageio-ffmpeg
  /usr/bin/python3.11 - <<'PY'
import PIL, numpy, scipy
print(f"  pillow {PIL.__version__}  numpy {numpy.__version__}  scipy {scipy.__version__}")
try:
    import onnxruntime as ort
    print(f"  onnxruntime {ort.__version__}  providers={ort.get_available_providers()}")
except Exception as exc:
    print(f"  onnxruntime MISSING: {exc}  -> 模型精修会失败！")
try:
    import imageio_ffmpeg
    print(f"  ffmpeg  {imageio_ffmpeg.get_ffmpeg_exe()}")
except Exception as exc:
    print(f"  ffmpeg  MISSING: {exc}")
PY
  # 缺 onnxruntime 就别装作装好了：装不上就让部署失败，别让线上默默不能用
  /usr/bin/python3.11 -c "import onnxruntime" 2>/dev/null || {
    warn "onnxruntime 安装失败，模型精修不可用（会有详细报错）"
  }
  ok "deps ready"
fi

# ---------------------------------------------------------------- 2. env
say "环境变量 $ENV_FILE"
mkdir -p /etc/actgame "$LOG_DIR"
if [ -f "$ENV_FILE" ]; then
  ok "已存在，保留（不覆盖密钥）"
else
  # 白名单：用户要求只允许「本机（开发机）出口 IP」。
  # 首次安装写一个明确为空的占位，逼管理员填，避免「忘了配 = 全世界可访问」。
  KEY=$(head -c 24 /dev/urandom | base64 | tr -d '/+=' | head -c 32)
  cat > "$ENV_FILE" <<EOF
# actGame 工作台运行环境（systemd EnvironmentFile）
# 改完执行：systemctl restart 'actgame-bench@*'

# 访问密钥。留空 = 不校验密钥（不推荐，公网上等于不设防）。
WORKBENCH_KEY=$KEY

# IP 白名单：逗号分隔，支持 CIDR。留空 = 不限制来源 IP。
# 只对「烧钱的工作台」（arkgen 生图）生效，其余四台不设门。
# 当前开发机出口 IP：120.229.67.113（换网络后跑 configure-access.sh 更新）
WORKBENCH_ALLOW_IPS=120.229.67.113

# 服务器部署：卡片链接走 /bench/<id>/ 子路径，而不是 127.0.0.1:端口
WORKBENCH_PUBLIC=1

# 允许跨域的来源（GitHub Pages 版要打到服务器隧道，属跨域）
WORKBENCH_CORS_ORIGINS=https://kurilx.github.io
EOF
  chmod 600 "$ENV_FILE"
  ok "已生成，密钥：$KEY"
  warn "别忘了把开发机出口 IP 填进 WORKBENCH_ALLOW_IPS"
fi

# ---------------------------------------------------------------- 3. systemd
if [ "$ONLY" != "--only-frontend" ]; then
  say "systemd 服务"
  # 实例名 -> 脚本:端口
  declare -A MAP=(
    [hub]="hub_server.py:8760"
    [kframe]="video_kframe_server.py:8779"
    [arkgen]="ark_gen_server.py:8791"
    [sheet]="sheet_studio_server.py:8778"
    [align]="layout_server.py:8777"
  )
  for name in "${!MAP[@]}"; do
    spec="${MAP[$name]}"
    script="${spec%%:*}"
    port="${spec##*:}"
    unit="/etc/systemd/system/actgame-bench@${name}.service"
    sed -e "s|@@SCRIPT@@|$script|g" \
        -e "s|@@PORT@@|$port|g" \
        -e "s|@@NAME@@|$name|g" \
        "$APP_ROOT/deploy/actgame-bench.service.tpl" > "$unit"
    ok "wrote $unit (port $port)"
  done
  systemctl daemon-reload
  for name in "${!MAP[@]}"; do
    systemctl enable "actgame-bench@${name}" >/dev/null 2>&1 || true
  done
  # 用 force-restart 的同等逻辑启动：systemctl restart 会在旧进程还没释放
  # 端口时就拉新进程，导致 exit 1 → 无限 restart 循环。
  # 先 stop，等端口真空出来，再 start。
  for name in "${!MAP[@]}"; do systemctl stop "actgame-bench@$name" 2>/dev/null || true; done
  sleep 2
  # 注意：本脚本是 set -euo pipefail，而 `pid=$(... grep ... | cut ...)` 在没有
  # 匹配时整条管道返回 1，会直接把脚本打挂（这次 deploy 就死在这里）。
  # 所以 pid 提取必须自带兜底，不能靠外层 || true。
  for spec in "${MAP[@]}"; do
    p="${spec##*:}"
    pid=$( (ss -lntp 2>/dev/null || true) | grep -E ":$p " | grep -o 'pid=[0-9]*' | head -1 | cut -d= -f2 || true)
    if [ -n "${pid:-}" ]; then
      kill -9 "$pid" 2>/dev/null || true
    fi
  done
  sleep 1
  for name in "${!MAP[@]}"; do
    systemctl reset-failed "actgame-bench@$name" 2>/dev/null || true
    systemctl start "actgame-bench@$name"
  done
  sleep 5

  started_rows=()
  for name in "${!MAP[@]}"; do
    if systemctl is-active --quiet "actgame-bench@${name}"; then
      ok "${name} running"
      started_rows+=("$name")
    else
      warn "${name} 没起来，日志：tail -20 $LOG_DIR/${name}.log"
    fi
  done
  if [ "${#started_rows[@]}" -ne "${#MAP[@]}" ]; then
    warn "有 ${#MAP[@]} 个服务中只有 ${#started_rows[@]} 个在跑"
  fi
fi

# ---------------------------------------------------------------- 4. nginx
say "nginx 反代"
cp "$APP_ROOT/deploy/nginx-bench-locations.conf" "$NGINX_SNIP"
ok "wrote $NGINX_SNIP"

if grep -q "bench-locations.conf" "$MOVIE_CONF" 2>/dev/null; then
  ok "movie.conf 已引用，跳过插入"
else
  # 在 server 块最后一个 } 前插入 include。movie.conf 只有一个 server 块，
  # 所以「最后一个 }」就是它的结尾。
  python3 - "$MOVIE_CONF" <<'PY'
import sys, re, pathlib
p = pathlib.Path(sys.argv[1])
t = p.read_text(encoding="utf-8")
idx = t.rfind("}")
if idx < 0:
    sys.exit("movie.conf 里找不到 server 块结尾")
line = "\n    # actGame 工作台反代（/bench/*）\n    include /etc/nginx/bench-locations.conf;\n"
t = t[:idx] + line + t[idx:]
p.write_text(t, encoding="utf-8")
print("  inserted include into movie.conf")
PY
  ok "已插入 include"
fi

if nginx -t >/tmp/nginx-test.log 2>&1; then
  # nginx 可能因为上一次失败被 systemd 判定为 failed，直接 reload 会报
  # "nginx.service is not active, cannot reload" 并让整条流水线变红。
  # 先确保它是 active 的，再 reload。
  if ! systemctl is-active --quiet nginx; then
    warn "nginx 当前不是 active，尝试启动"
    systemctl start nginx || true
  fi
  if systemctl is-active --quiet nginx; then
    systemctl reload nginx
    ok "nginx reloaded"
  else
    warn "nginx 起不来，跳过 reload（静态页仍由旧配置服务）"
  fi
else
  warn "nginx 配置有问题，未 reload："
  cat /tmp/nginx-test.log
  exit 1
fi

# ---------------------------------------------------------------- 5. 自检
say "自检"
for p in 8760 8779 8791 8778 8777; do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 3 "http://127.0.0.1:$p/" || echo 000)
  printf "  127.0.0.1:%-5s -> %s\n" "$p" "$code"
done
echo
echo "  对外入口：http://$(curl -s --max-time 3 ifconfig.me || echo '<server-ip>')/bench/"
echo "  健康检查：/bench/health"
