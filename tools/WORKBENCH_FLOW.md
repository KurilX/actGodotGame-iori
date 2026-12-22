# 通用序列工作台

**出口是 PNG 序列，不是游戏工程。** 四个入口分别是视频 K 帧、Ark 生图、帧表切帧和帧对齐。导航页不生成素材、不请求密钥；即使后台不可用，也可以打开工位页面。帧对齐可在静态页面打开已下载的 ZIP。

1. 视频 K 帧台导出后，沿原有的「在切帧台打开」继续。也可在切帧台自己选择素材。如果指定来源不存在，会停下提示，不会打开其他素材。
2. 检查切帧顺序、hold 和输出规格。相同尺寸的序列默认保留源 PNG 的整个画布与像素位置。80×80 是可选旧纹理规格，不代表游戏单位；300×300 画布不自动缩小。颜色处理、裁切和缩放是主动选择。
3. 「导出帧 + 时长表」会产生新的不可变批次。结果卡展示批次、来源、动作、帧数、尺寸、停留节拍以及总览。可以下载 ZIP 或一键将同一批次带到帧对齐台；重新导出不覆盖旧批次。
4. 在对齐台按帧调整位置、缩放和 hold，再下载新的 PNG 序列 ZIP。离线时打开原始 ZIP 也能继续，文件仅留在浏览器内。未编辑的 PNG 保留原字节；编辑后的包记录上一次的批次 ID。**无应用到工程按钮。**
5. 可选的「本仓库素材参考」只用于查看已有素材与实际显示比例、帧数。该页面下载参考布局，不修改项目。素材未部署时不影响通用序列模式。hold 只描述序列播放节拍，并不会改变由游戏进度驱动的命中、冲刺或受击时机。

### 可移植格式

平铺的 UTF-8、STORE ZIP：`manifest.json`（`sequence-batch/v1`）、`durations.json` 与序列 PNG。首次从切帧台导出还包含 `_contact.png` 总览。清单内 `clips[].frames[]` 是唯一顺序，`hold / fps` 是每帧秒数。可独立复制，不依赖绝对路径。批次下载不包含密钥；图像本身及素材名仍需由使用者自行审查后分享。

### 从任意磁盘启动（Windows）

```powershell
.\tools\start_workbenches.ps1 -Check
.\tools\start_workbenches.ps1 -Python 'F:\my-env\Scripts\python.exe' -Check
.\tools\start_workbenches.ps1
```

使用显式解释器，或按顺序检查项目 .venv / venv 与可发现的兼容 Python（3.10+）；选择可满足最多工位依赖的解释器。切帧需 numpy、Pillow、scipy；视频工位还需 imageio-ffmpeg。AI 抠像模型等可选资源由对应工位报告。脚本不安装软件，不更改 PATH，不重启占用端口的现有服务。`-Stop` / `-Restart` 只管本脚本从当前目录启动并验证过的进程。可到本机 8760 端口打开导航页。

### 旧项目适配器（开发者按需手动使用）

`_apply_sheet_frames.py` 与上述网页无调用关系，仅服务已有 Iori 本地工具链。**默认只列计划。** 示例：

```
python tools/_apply_sheet_frames.py --id BATCH --frames
python tools/_apply_sheet_frames.py --id BATCH --frames --apply
python tools/_apply_sheet_frames.py --rollback RUN_ID
python tools/_apply_sheet_frames.py --rollback RUN_ID --apply
```

动作、目标引用、帧数、帧顺序、像素尺寸或驱动不符时整批停止。仅 SpriteFrames 自驱动的动作可显式加 `--timing`。验证通过才在本地 .godot/workbench-rollback 下建立回滚点；后续手工改动不会被回滚覆盖。不存在自动项目导入或部分写入模式。

### 验收

- `python -m pytest -q tools/tests/test_sequence_workbench.py`：默认零写入、拒绝不一致、提交/回滚、80/300 无损序列、来源丢失。
- `python tools/verify_sequence_workbench.py --browser "你的 Chrome 路径"`：需要 Playwright；隔离素材与本机端口，真后台走切帧、批次交接、离线编辑及 ZIP 导出；模拟各服务掉线、需授权与恢复，不使用云端生成。
- `python tools/verify_workbench_public.py`：对实际 Pages 页面和其声明的公共 JSON 只读 GET，无 key、不花费生成额度。网络、跨域或服务未放行时报告不可用，而不是以 CI 绿灯代替验收。
