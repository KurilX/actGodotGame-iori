[Unit]
Description=actGame workbench: %i
After=network.target

[Service]
Type=simple
WorkingDirectory=/opt/actgame
# 密钥与白名单从 /etc/actgame/bench.env 读，单位里不写任何秘密
EnvironmentFile=/etc/actgame/bench.env
# %i 是实例名（hub / kframe / arkgen / sheet / align），映射到具体脚本与端口
ExecStart=/usr/bin/python3.11 -u /opt/actgame/tools/@@SCRIPT@@ --port @@PORT@@ --host 127.0.0.1
Restart=always
RestartSec=3
# 模型推理会吃 CPU，别让它把 sshd/nginx 拖死
CPUQuota=200%

# 内存上限：**不要设 MemoryMax**。
# RMBG-1.4 是 1024x1024 输入 + 168MB 权重，onnxruntime 峰值 RSS 实测
# 1.1GB 以上；原来设 1200M，推理时被 cgroup OOM-kill（SIGKILL status=9），
# 表现为「精修跑一半服务就死、进度条卡住」，而系统本身毫发无损。
# 机器只有 1.8G 内存，与其在内核层被 OOM 杀掉（还连带重启循环），
# 不如让它在进程内分配失败、抛出可读的 Python 异常 —— 前端能显示原因。
# 真要防内存，用 MemoryHigh 做软限制（只压制、不杀进程）。
MemoryHigh=1400M

StandardOutput=append:/var/log/actgame/@@NAME@@.log
StandardError=append:/var/log/actgame/@@NAME@@.log

[Install]
WantedBy=multi-user.target
