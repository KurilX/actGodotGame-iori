# 蚀月教区 / Bloodmoon precinct set

15 间探索房间各有三幅原生像素景片：远景、建筑中景、前景结构。相机位移经过不同系数取整，地形石板则始终按世界坐标贴住真实碰撞表面。祭衣间的管风琴、工坊未装框的彩窗、渡口吊棺和升井配重并非可交互机关；真正可踩踏的地方以亮石边标明。第 16 间直接使用经确认的血月礼拜堂原画。

- `bake.cjs`：手工设置建筑组合，用原生 Node.js 离线烘焙，无 npm 包、网络、图像模型或 sprite-gen 依赖。`node art/bloodmoon/set/bake.cjs` 即可重建全部 45 张 PNG。
- 绘制所有独特地标的同时，从本仓库已批准的 `art/crimson_chapel/boss/chapel.png` 剪裁门楣、柱础、织物、圣像及石材做局部复用，跨房间维持连续的材质语言。
- `src/bloodmoon/region_set.gd`：运行时每房最多加载三层烘焙帧和同一张礼拜堂纹理。地表与装饰层为 retained CanvasItem，只有少量空气/水光以 9 Hz 重绘。
- `verify_set.gd`：使用实际地图碰撞表，以 Godot 480×270 GPU 渲染全部 16 房。命令 `godot --path . --resolution 480x270 --script res://art/bloodmoon/set/verify_set.gd`，输出到 `.godot/bloodmoon-render/`。受限目录下可加 `-- --png-stdout` 导出拼图，无须写游戏存档。它验证美术加载与可视性，不代替实际移动、战斗或存读档的功能测试。
