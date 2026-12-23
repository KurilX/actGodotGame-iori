# HD-2D stage shell | 章节连续布景

The 12 `art/hd2d/stage/zone_XX.glb` files are original, joinable architectural sections, **not the earlier standalone landmarks**. Each one is a single flat-faceted mesh with at most four standard glTF surfaces, no textures, no collisions and no animation. Windows, breaks and ribs actually have openings and side faces. Use as the distant playable-room wall and canopy layer; the runtime's supporting decks, route collision, HUD and actor rendering are independent.

## Contract

Local X spans −0.5…+0.5. Godot Y is upright, from the foundation lip at 0 to the top lintel at 1. Godot +Z projects forward from the nominal wall plane Z=0. Leave the continuous foundation and roof edge in register across adjacent bays; stagger depth/height of a second band or skip bays so background silhouettes are visible through the openings. Do not cast full-screen silhouette shadows from the distant band onto the player; the visual deck shadows should come from nearer blocking shapes.

Material order refers to names rather than optional glTF primitive order: `01_Cavity`, `02_FrontFace`, `03_SplitEdge`, `04_SeamLight`. Albedo palettes are drawn from `levels/thread.json`. The colored emissive surface is reserved for thin seams and recessed practical lighting, not general fill. Nearer cutaway architecture and decor must not read as gameplay platforms.

## Roles

- 月瓷庭: two ranks of open arched ribs with masonry seams, celestial sightline.
- 荧菌深林: projecting broken root canopy and hung spore threads.
- 熔铜坞: a continuous pressure main and overhead pipe shelf above furnace pier apertures.
- 霜铃山: ice rim, wide broken eaves and stepped descending canopy.
- 沉潮廊: pressure bulkheads above open flood bars.
- 流沙日轮: tilted carved stone shoulders surrounding broken solar ribs.
- 赤花古园: graft limbs and pergola ties.
- 风暴列岛: tall storm port facade with differently set fore and aft diagonal braces.
- 无字书海: library shelves containing multiple thickness planes, visible through stacks.
- 镜晶渊: full large rift faces with oblique views through them, raised crystal facets and tiny seam lights.
- 星轨塔: broken observatory colonnade and depth-offset instruments.
- 破晓织机: spanning structural beams, cloth baffles, partial clearance through suspended warp.

## Build and review

```sh
blender -b --factory-startup -t 2 --python-exit-code 2 -P tools/hd2d/build_stage.py
blender -b --factory-startup -t 2 --python-exit-code 2 -P tools/hd2d/check_stage.py
blender -b --factory-startup -t 2 --python-exit-code 2 -P tools/hd2d/build_stage.py -- --proof-only --proof /path/outside/repo
```

12/12 exports reimported and passed single-mesh budget, size, normalized horizontal edge and vertical datum, triangle area, and opening/depth checks. Results: 172–996 triangles per bay, nominal dimensions 1×1×0.178–0.210, direct test rays through real holes 28.7%–66.8% from the front. The proof command uses the actual reimported GLBs behind a cutaway lit platform and the repository's unmodified player sprite for scale in three example chambers. **These are design/blockout renders**, not screenshots of the game.

[Hard Surface](https://github.com/scenario-labs/skills/blob/main/skills/dcc/blender/scenario-blender-hard-surface/SKILL.md) informed shaped edges and planar wall facets that catch light; [Lighting/Rendering](https://github.com/scenario-labs/skills/blob/main/skills/dcc/blender/scenario-blender-lighting-rendering/SKILL.md) informed motivated practical lights/dim fill and separate proof views; [Export](https://github.com/scenario-labs/skills/blob/main/skills/dcc/blender/scenario-blender-export/SKILL.md) informed floor alignment, standard GLB materials, and reimporting the exact export. No external scripts or assets used.
