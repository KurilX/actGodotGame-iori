# 《缀》战斗音效：重甲
选自战斗试听台 B 版。以 SpritePilot 的 [Combat Sound Effects](https://spritepilot.com/free-game-assets/sound-effects/combat) 为唯一外部声音来源；授权为 CC0 1.0，原始声明随派生资产见 `assets/audio/heavy_armor/LICENSE.txt`。仅包含裁剪、对齐、改变播放速度、音量平衡和叠层后的游戏音效；音乐不变。

| 事件 | SpritePilot 原始样本 | 在游戏中何时播放 |
|---|---|---|
| 挥空、重挥 | Sword swing（重挥较慢） | 攻击动画开始，不等命中 |
| 轻击命中 | Armor hit + Kick | 实际命中；挥空不播放 |
| 重击命中 | Axe hit + Hammer smash | 实际命中；不会复播挥刀或叠加普通音 |
| 弹反 | Parry + 少量 Sword clash | 成功反弹时；踏线仍用原声 |
| Boss 震、爆、波 | Sword draw / Hammer smash + Body fall | 蓄力和出招分别由状态机触发，不硬写试听时间 |
| 玩家受击 | Kick + Body fall | 生命真的减少时 |
| 破甲、绝招提示、其他招式与移动、音乐 | 《缀》原素材 | 原流程不变 |

验收：先在第一章木桩旁分别挥空、轻击和重击，再在 Boss 房试听近战；确认弹反锐利、蓄力与重落地清楚分离。旧的文件保留在项目中，可回滚本分支提交。
