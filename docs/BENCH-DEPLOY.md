# 工作台部署

四个工作台（视频 K 帧 / Ark 生图 / 帧表切帧 / 帧对齐）+ 一个导航中心，
后端跑在个人服务器，前端**两份**：服务器自带一份、GitHub Pages 一份。

## 线上地址

| 入口 | 地址 | 说明 |
|---|---|---|
| **服务器站** | <http://8.134.99.108/bench/> | 前端 + 后端同机，nginx 反代 |
| **GitHub Pages 站** | <https://kurilx.github.io/actGodotGame-iori/workbench/> | 纯静态，API 打到服务器 |
| 本机 | <http://127.0.0.1:8760/> | 不校验密钥 |

## 访问控制（重要）

**只有生图工作台（arkgen）要门，其余四台公开。** 生图台会花真实 plan 额度，
所以给它配密钥 + IP 白名单；hub / K 帧 / 帧表 / 帧对齐不烧钱，锁了只会让人
每打开一次就弹密钥框，所以它们一律不设门。

配置在服务器 `/etc/actgame/bench.env`：

| 变量 | 作用 |
|---|---|
| `WORKBENCH_KEY` | 访问密钥，请求头 `X-Access-Key`；`<img>`/`<video>` 等带不了头的请求走 `?key=` 查询参数 |
| `WORKBENCH_ALLOW_IPS` | IP 白名单，逗号分隔支持 CIDR；**当前放行 120.229.67.113（开发机出口 IP）** |
| `WORKBENCH_CORS_ORIGINS` | 允许跨域的来源（Pages 站要打到服务器） |

实现层面：`bench_auth.from_env(required=...)` 只有 `required=True` 的进程
（仅 arkgen）才读这两个变量；其余四个传 `required=False`，无论 `bench.env`
里配了什么都是空 Guard 全开。静态页面永远放行（`gate()` 只挡 `/api/*`），
`127.0.0.1` 永远放行，服务器自己探活不会自锁。

> ⚠️ 已知代价（用户 2026-12-11 明确接受）：其余四台对本机之外完全无门——
> 任何人知道 `8.134.99.108` 就能起停工作台、触发导出写盘、拿 `/api/model-job`
> 跑模型烧 CPU。它们不烧钱，所以不设防。
> 万一要临时收紧：`WORKBENCH_AUTH=1` 可强制让 `required=False` 的台也上锁。

改完配置执行：

```bash
bash /opt/actgame/deploy/force-restart.sh
```

前端解锁：生图台会弹浮层要密钥，填对一次存进浏览器 `localStorage`，
之后自动带上。`Ctrl+Shift+K` 可换密钥。

> 白名单**只影响生图台**。换网络（换城市 / 换 WiFi / 运营商重拨）后
> 生图台会 403，需要更新白名单：
> ```bash
> bash /opt/actgame/deploy/ensure-allow-ip.sh '<新IP>'
> ```
> CI 每次部署都会调用 `ensure-allow-ip.sh 120.229.67.113`（合并式写入，
> 不覆盖已有 IP，也不碰密钥）。当前白名单在服务器上查：
> `grep ALLOW_IPS /etc/actgame/bench.env`

## 服务器结构

```
阿里云 ECS 8.134.99.108 (2C2G, Alibaba Cloud Linux 3)
├── nginx :80
│     /                   → /opt/movie/www         （movieCommentAnalysis，原有）
│     /bench/             → /opt/actgame/www       （静态页，alias 直发）
│     /bench/<id>/api/    → 127.0.0.1:<port>/api/  （反代给 Python）
│     /bench/health       → 固定 JSON              （给 CI 探活）
├── actgame-bench@hub     :8760   导航中心
├── actgame-bench@kframe  :8779   视频 K 帧
├── actgame-bench@arkgen  :8791   Ark 生图
├── actgame-bench@sheet   :8778   帧表切帧
├── actgame-bench@align   :8777   帧对齐
└── movie-backend :8081 / mysqld :3306             （原有，不受影响）

/opt/actgame/
├── tools/          代码（只放 server 会 import 的文件）
├── www/            静态页（CI 覆盖写入）
├── deploy/         安装/重启/验收脚本
├── docs/refs/ai/   生图台账、K 帧产物、参考视频
├── art/characters/ori/frames/   游戏帧
└── tools/vendor/models/         两个 ONNX 抠图模型（336MB）
```

管理命令：

```bash
systemctl status 'actgame-bench@*'
systemctl restart actgame-bench@kframe
tail -f /var/log/actgame/kframe.log
bash /opt/actgame/deploy/verify-all.sh     # 30 项验收
```

## 为什么静态页由 nginx 直发，不交给 Python

nginx 把 `/bench/<id>/` 拆成两段：静态走 `alias`，API 走 `proxy_pass`。

好处：

- Python 崩了 / 正在重启时，页面本身还在，能显示错误和解锁框，而不是 502
- 前端产物是**构建期注入 API_BASE** 的，不需要 Python 再改写 HTML
- Pages 版与服务器版复用同一套构建逻辑，只换 API_BASE

## 一份源码，三种形态

`tools/build_bench_frontend.py` 把 HTML 里写死的 `'/api/...'` 改写出前缀：

| `--mode` | API_BASE | 用途 |
|---|---|---|
| `local` | 空串（同源根路径） | 本机跑服务 |
| `server` | `/bench/<id>` | 服务器部署，nginx 反代 |
| `pages` | `<隧道地址>/bench/<id>` | GitHub Pages，跨域打到服务器 |

## GitHub Actions

`.github/workflows/deploy-web.yml`，push 到 main 或手动触发：

```
build-game  ──┐
              ├─→ deploy-pages    （游戏 → /，工作台 → /workbench/）
build-bench ──┤
              └─→ deploy-server   （同步代码 + 静态页 + 重启 + 验收）
```

需要的 Secrets / Variables：

| 名称 | 类型 | 值 |
|---|---|---|
| `DEPLOY_SSH_KEY` | Secret | 部署私钥全文 |
| `DEPLOY_HOST` | Secret | `8.134.99.108` |
| `BENCH_API_BASE` | Variable | `https://<服务器隧道地址>` |

每次部署都会跑验收，任何一项失败 workflow 变红，不会静默部署成功。

## 关于 HTTPS

服务器在中国大陆且无备案域名，Let's Encrypt 验证流量被拦（详见
movieCommentAnalysis 的部署文档）。所以：

- **服务器站**用 `http://8.134.99.108/bench/`，同源，正常
- **Pages 站**是 HTTPS，浏览器会拦 `http://` 请求，必须走 HTTPS 隧道：
  服务器上 `cloudflared tunnel --url http://127.0.0.1:80`（已在跑），
  拿到 `https://xxx.trycloudflare.com`，填进 `BENCH_API_BASE`

> quick tunnel 的域名**重启就变**。变了要同时更新两处：
> GitHub Variable `BENCH_API_BASE`，然后重跑 workflow。
> 想要固定域名得用 named tunnel + 自有域名。

## 首次安装 / 手工部署

```bash
# 服务器上
bash /opt/actgame/deploy/install.sh              # 装 python3.11、依赖、systemd、nginx
bash /opt/actgame/deploy/configure-access.sh '<开发机IP>'  # 设白名单
```

`install.sh` 是幂等的：已存在的 `bench.env` 不会被覆盖（避免冲掉密钥）。

素材/模型单独同步（不进 git）：

```bash
bash deploy/sync-data.sh 8.134.99.108 ~/.ssh/movie_deploy_ed25519
```

## 踩过的坑

| 症状 | 根因 | 修法 |
|---|---|---|
| 四个工作台全显示「异常 403」 | hub 健康检查走 `/bench/<id>/` 对外路径，撞上自己的鉴权 | 改成直连 `127.0.0.1:<port>` 并带内部密钥 |
| 所有子页面 API 打到 8760 | 子页面引用 `../__bench_config.js`，读到了根目录那份 | 每个目录各放一份，用裸文件名引用 |
| Pages 版所有请求 "blocked by CORS" | 前端用 `credentials:'include'`，服务端没回 `Allow-Credentials` | 加该头（回显精确 origin，不用 `*`） |
| `nginx -t` 明明通过却报失败 | 成功输出是「the configuration file ... syntax is ok」，grep 关键字写窄了 | 改用退出码判断 |
| 服务不停 `activating` + "Address already in use" | `systemctl restart` 在旧进程释放端口前就拉新的 | `force-restart.sh`：stop → 等端口空 → kill 残留 → start |
| K 帧 / 帧表启动即崩 | install.sh 漏装 scipy（`video_matte` / `sheet_cutter` 要用） | 补进依赖列表 |
| 页面能开但没有任何数据 | 只同步了代码和静态页，素材目录是空的 | `deploy/sync-data.sh` 单独同步 |
