# HD-2D 立体舞台

战役仍是原来的二维玩法：碰撞、台阶、单向平台、门、镜头跟随、存档及战斗判定没有改为 3D。已放行的读招特效和 HUD 都在美术层之上。

- **M → 章节地图 → 光影 HD-2D**：十二章各有一件原创 Blender 建筑／地标。两个远景面后的剪影、中景里按房间布局选址的立体窗龛和可走路面的纵深顶面分开画。模型采用固定大小的 224×168 透明三维视口；同一房间复用一张实时成像，不会为每个地标重绘整套场景。相机有明显位移时才更新角度，静止时不持续绘制。房间色光同时作用于背景、模型和人物，留出脚下投影与攻击预警的对比。瓷灯村与菌桥村用同一套模型的离线成像，在远岸做低速视差。
- **柔和**：只用 Blender 烘焙的透明图，不申请 3D 视口；平台薄顶面、原版光照和角色可读性保留。适合弱 GPU / Web。
- **关**：禁用新增美术层和材质调光；保持原始二维场景。关闭震屏也会锁定新增的镜头角度和远景视差。
- **兼容**：使用 Godot 4 的 Compatibility / WebGL 2；不依赖 Forward+、实时 GI、SSR、体积雾或外部素材服务器。原有桌面/Web 入口和公开工作台独立。

## 素材与复验

十二套原始模型、静态图、三角面预算和离线复现方法见 [Blender 资产说明](../tools/hd2d/ASSETS.md)。`levels/campaign_atlas.json` 提供现有房间空间坐标；美术不修改关卡源数据。

```sh
godot --headless --path . --import
godot --headless --path . --script res://tools/verify_hd2d.gd
godot --path . --rendering-method gl_compatibility --script res://tools/verify_hd2d.gd
```

最后一条需要真正的图形设备；headless 只验证地图、资产和降级契约，不能代替实机帧率或截图。已有的 `tools/capture_chapter_lighting.gd` 可在更新前后固定机位拍摄月瓷、熔铜、镜晶、Boss 与窄窗口。
