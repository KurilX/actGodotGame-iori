#!/usr/bin/env bash
# 重写 kframe 的 systemd unit（去掉 MemoryMax，改 MemoryHigh）
set -eu

TPL=/opt/actgame/deploy/actgame-bench.service.tpl
UNIT=/etc/systemd/system/actgame-bench@kframe.service

sed -e 's|@@SCRIPT@@|video_kframe_server.py|g' \
    -e 's|@@PORT@@|8779|g' \
    -e 's|@@NAME@@|kframe|g' \
    "$TPL" > "$UNIT"

systemctl daemon-reload
systemctl restart actgame-bench@kframe
sleep 5

echo "--- 内存限制 ---"
systemctl show -p MemoryMax -p MemoryHigh actgame-bench@kframe
echo "--- 状态 ---"
systemctl is-active actgame-bench@kframe
echo "--- 当前内存占用 ---"
systemctl show -p MemoryCurrent actgame-bench@kframe
