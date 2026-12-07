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
MemoryMax=1200M

StandardOutput=append:/var/log/actgame/@@NAME@@.log
StandardError=append:/var/log/actgame/@@NAME@@.log

[Install]
WantedBy=multi-user.target
