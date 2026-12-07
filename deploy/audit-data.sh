#!/usr/bin/env bash
# 服务器上到底存了什么数据 —— 逐目录列出来
set -u
echo "=== /opt/actgame 各目录体积 ==="
du -sh /opt/actgame/* 2>/dev/null | sort -rh
echo
echo "=== 总计 ==="
du -sh /opt/actgame 2>/dev/null
echo
echo "=== 数据目录明细 ==="
for d in /opt/actgame/docs/refs/ai/gen \
         /opt/actgame/docs/refs/ai/kframes \
         /opt/actgame/docs/refs/ai/sheet_frames \
         /opt/actgame/art/characters/ori/frames; do
  if [ -d "$d" ]; then
    printf "  %-46s %6s  %4s 个文件\n" "${d#/opt/actgame/}" \
      "$(du -sh "$d" 2>/dev/null | cut -f1)" \
      "$(find "$d" -type f 2>/dev/null | wc -l)"
  fi
done
echo
echo "=== docs/refs/ai 顶层文件 ==="
ls -lh /opt/actgame/docs/refs/ai/*.* 2>/dev/null | awk '{print "  "$5" "$9}'
echo
echo "=== 模型 ==="
ls -lh /opt/actgame/tools/vendor/models/ 2>/dev/null | awk 'NR>1{print "  "$5" "$9}'
