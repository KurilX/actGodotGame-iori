#!/usr/bin/env bash
# 把工作台需要的素材/模型同步到服务器（从本地 Windows 用 scp 调用）
#
# 只传这些，不传整个仓库（仓库里还有大量截图与历史产物）：
#   art/characters/ori/frames/      游戏帧（帧对齐工作台的输入）
#   docs/refs/ai/gen/               生图台账与历史图
#   docs/refs/ai/sheet_frames/      帧表切帧产物
#   docs/refs/ai/kframes/           K 帧导出产物
#   docs/refs/ai/*.json             各工作台的布局/草稿
#   docs/refs/ai/*.mp4              参考视频（K 帧工作台输入）
#   tools/vendor/models/*.onnx      抠图模型
set -eu
HOST="${1:?用法: sync-data.sh <host> <ssh-key>}"
KEY="${2:?需要 ssh key 路径}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SSH="ssh -i $KEY -o StrictHostKeyChecking=no"
SCP="scp -i $KEY -o StrictHostKeyChecking=no"

echo "== 1/6 游戏帧 =="
$SSH "root@$HOST" "mkdir -p /opt/actgame/art/characters/ori/frames"
$SCP -r "$ROOT/art/characters/ori/frames/." "root@$HOST:/opt/actgame/art/characters/ori/frames/"

echo "== 2/6 生图台账 =="
$SSH "root@$HOST" "mkdir -p /opt/actgame/docs/refs/ai/gen"
$SCP -r "$ROOT/docs/refs/ai/gen/." "root@$HOST:/opt/actgame/docs/refs/ai/gen/"

echo "== 3/6 帧表切帧产物 =="
if [ -d "$ROOT/docs/refs/ai/sheet_frames" ]; then
  $SSH "root@$HOST" "mkdir -p /opt/actgame/docs/refs/ai/sheet_frames"
  $SCP -r "$ROOT/docs/refs/ai/sheet_frames/." "root@$HOST:/opt/actgame/docs/refs/ai/sheet_frames/"
fi

echo "== 4/6 K 帧产物 =="
if [ -d "$ROOT/docs/refs/ai/kframes" ]; then
  $SSH "root@$HOST" "mkdir -p /opt/actgame/docs/refs/ai/kframes"
  $SCP -r "$ROOT/docs/refs/ai/kframes/." "root@$HOST:/opt/actgame/docs/refs/ai/kframes/"
fi

echo "== 5/6 配置与参考视频 =="
for f in frame_layout.json sheet_studio.json kframe_draft.json; do
  [ -f "$ROOT/docs/refs/ai/$f" ] && $SCP "$ROOT/docs/refs/ai/$f" "root@$HOST:/opt/actgame/docs/refs/ai/" || true
done
for f in "$ROOT/docs/refs/ai/"*.mp4; do
  [ -f "$f" ] && $SCP "$f" "root@$HOST:/opt/actgame/docs/refs/ai/" || true
done

echo "== 6/6 抠图模型 =="
$SSH "root@$HOST" "mkdir -p /opt/actgame/tools/vendor/models"
$SCP "$ROOT/tools/vendor/models/"*.onnx "root@$HOST:/opt/actgame/tools/vendor/models/"

echo "== 完成 =="
$SSH "root@$HOST" "du -sh /opt/actgame/art /opt/actgame/docs /opt/actgame/tools/vendor 2>/dev/null"
