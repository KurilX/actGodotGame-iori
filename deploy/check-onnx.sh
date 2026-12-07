#!/usr/bin/env bash
# 安装/校验模型推理依赖
set -u
PY=/usr/bin/python3.11

echo "=== 安装 onnxruntime ==="
$PY -m pip install --quiet --root-user-action=ignore onnxruntime 2>&1 | tail -5

echo "=== 校验 ==="
$PY - <<'PY'
mods = []
try:
    import onnxruntime as ort
    mods.append(f"onnxruntime {ort.__version__} providers={ort.get_available_providers()}")
except Exception as exc:
    mods.append(f"onnxruntime MISSING: {exc}")
for name in ("PIL", "numpy", "scipy"):
    try:
        m = __import__(name)
        mods.append(f"{name} {getattr(m, '__version__', '?')}")
    except Exception as exc:
        mods.append(f"{name} MISSING: {exc}")
print("\n".join("  " + m for m in mods))
PY

echo "=== 用真实模型跑一次推理（最硬的验证）==="
$PY - <<'PY'
import sys
sys.path.insert(0, "/opt/actgame/tools")
try:
    import numpy as np
    import video_matte as vm
    rgb = np.full((256, 256, 3), 255, np.uint8)
    rgb[80:180, 90:170] = (40, 60, 120)
    a = vm.alpha_for(rgb, engine="rmbg")
    print(f"  rmbg 推理 OK：alpha 形状={a.shape} 非零={int((a > 0).sum())}")
except Exception as exc:
    import traceback
    traceback.print_exc()
    print(f"  FAILED: {exc}")
PY
