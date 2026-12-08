#!/usr/bin/env bash
# 验证 low_power 判断与 arena 设置是否真的生效
set -u
/usr/bin/python3.11 - <<'PY'
import os, sys
sys.path.insert(0, "/opt/actgame/tools")

# 先看原始值
with open("/proc/meminfo") as f:
    for line in f:
        if line.startswith(("MemTotal:", "MemAvailable:")):
            print(" ", line.strip())

import video_matte as vm
print("low_power:", vm._mem_low_power())

# 手动看 session options 实际值
import onnxruntime as ort
opts = ort.SessionOptions()
opts.enable_cpu_mem_arena = False
opts.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
print("arena 关闭后 enable_cpu_mem_arena =", opts.enable_cpu_mem_arena)
print("sequential mode =", opts.execution_mode)
PY
