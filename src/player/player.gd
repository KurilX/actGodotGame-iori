extends CharacterBody2D
## 主角「织」——Q 版像素动作控制
##
## 数值来源：docs/01-游戏规划.md v0.4 4.1/4.2 节
## 手感三件套：Coyote Time / 跳跃缓冲 / 高松手减速度
##
## 战斗系统（v0.5）：
##   - 轻攻击四连连段树，可取消窗口内接下一段
##   - 闪避带无敌帧，完美闪避触发子弹时间
##   - 攻击判定由 AttackHitbox 子节点驱动，与动画帧对齐

# ── 手感数值（游戏像素/秒，v0.4 定稿，勿随意改） ──
const RUN_SPEED := 144.0          # 跑速
const ACCEL := 1700.0             # 加速度 → 约 0.107s 到满速
const DECEL_GROUND := 1650.0      # 地面松手减速度（响应优先于物理真实）
const DECEL_AIR := 900.0          # 空中减速稍缓，保留一点惯性
const GRAVITY := 1350.0           # 重力
const GRAVITY_RISE_MUL := 0.82    # 上升时重力打折 → 手感更飘
const GRAVITY_FALL_MUL := 1.15    # 下落时重力加强 → 落地更脆
const MAX_FALL := 570.0           # 最大下落速度
const JUMP_VELOCITY := -360.0     # 跳跃初速 → 实测顶点 58.5px（屏高 21.7%）
                                  # 注意：文档里的 -398 是按基础重力算的；实际上升期重力
                                  # 乘了 0.82，所以初速要降到 -360 才能压出 58.5px 的顶点
const JUMP_CUT_MUL := 0.45        # 提前松键的截断系数（小跳约 14px）
const COYOTE_TIME := 0.10         # 离开平台后仍可跳
const JUMP_BUFFER := 0.12         # 落地前按跳会自动补跳
const AIR_CONTROL_MUL := 0.85     # 空中水平控制倍率
const TURN_BOOST := 2.2           # 反向输入时的减速倍率（急转向响应，动作游戏必备）

# ── 轻攻击四连连段树（v0.5） ──
# 每段：总时长 / 判定开启区间 / 伤害 / 前冲 / 判定框尺寸(w,h,offset_x,offset_y)
# offset 以角色脚底为原点，y 向上为负
# **hit_on 从 0.06 缩到 0.02**：弹反要靠"在弹幕到达前一刻挥剑"，
# 起手 0.06 秒（120Hz 下 7 帧）太晚 —— 实测弹幕 2 帧就能撞上玩家，
# 判定框还没开就已经吃伤害了，弹反根本来不及。改成 0.02（2.4 帧）。
const COMBO := [
	{"dur": 0.24, "hit_on": 0.06, "hit_off": 0.16, "dmg": 1, "lunge": 10.0,
	 "box": Vector4(22, 18, 14, -26)},
	{"dur": 0.22, "hit_on": 0.05, "hit_off": 0.15, "dmg": 1, "lunge": 6.0,
	 "box": Vector4(24, 18, 15, -26)},
	{"dur": 0.30, "hit_on": 0.08, "hit_off": 0.20, "dmg": 2, "lunge": 4.0,
	 "box": Vector4(26, 26, 15, -24)},
	{"dur": 0.36, "hit_on": 0.08, "hit_off": 0.22, "dmg": 3, "lunge": 26.0,
	 "box": Vector4(30, 30, 18, -24)},
]
const COMBO_MAX := 4
const COMBO_INPUT_WINDOW := 0.55   # 上一段结束后多久内按攻击仍接下一段
const COMBO_CANCEL_AFTER := 0.55   # 一段进度过这个比例后允许取消进下一段

# ── 重攻击三连（v0.6） ──
# 与轻攻击的区别（这是设计上的三条硬线，不只是数值放大）：
#   1. **时间更长**：每段 0.55~0.85s（轻攻击 0.22~0.36s），有明确的蓄力前摇
#   2. **幅度更大**：前冲距离翻倍以上，判定框更大，第2段还能打到上方
#   3. **反馈更重**：顿帧更久、震屏更狠，命中时停顿感明显
#
# 连段规则也与轻攻击不同：重攻击几乎不能取消（HEAVY_CANCEL_AFTER = 0.92），
# 必须等这一段走完，否则「重」就没有代价。
const HEAVY_COMBO := [
	# 第1段：蓄力横扫 —— 前摇长，横向大范围
	{"dur": 0.55, "hit_on": 0.20, "hit_off": 0.34, "dmg": 5, "lunge": 22.0,
	 "box": Vector4(34, 30, 20, -26), "hitstop": 0.08, "shake": 2.5},
	# 第2段：上挑重斩 —— 打高，判定框向右上延伸
	{"dur": 0.62, "hit_on": 0.22, "hit_off": 0.38, "dmg": 7, "lunge": 14.0,
	 "box": Vector4(30, 42, 18, -34), "hitstop": 0.09, "shake": 3.0},
	# 第3段：泰山压顶 —— 跃起下砸，最大伤害与最强反馈
	{"dur": 0.85, "hit_on": 0.34, "hit_off": 0.52, "dmg": 12, "lunge": 30.0,
	 "box": Vector4(40, 36, 22, -22), "hitstop": 0.14, "shake": 5.0},
]
const HEAVY_MAX := 3
const HEAVY_INPUT_WINDOW := 0.35   # 比轻攻击更短：重攻击接段要更精确
const HEAVY_CANCEL_AFTER := 0.92   # 几乎不能取消，必须打完

# 顿帧（hitstop）：命中瞬间把时间流速压到很低，制造打击感
const HITSTOP_SCALE := 0.05

# ── 闪避（v0.5） ──
const DASH_SPEED := 300.0
const DASH_DURATION := 0.20
const DASH_COOLDOWN := 0.28
const DASH_INVULN := 0.16         # 无敌帧比位移短，落地后恢复可被打
const DASH_FRAMES := 4
const PERFECT_WINDOW := 0.12      # 受击前这段时间内闪避 = 完美闪避
const BULLET_TIME_SCALE := 0.35   # 子弹时间倍率
const BULLET_TIME_DUR := 0.60

# ── 受击 ──
const HURT_STUN := 0.28           # 受击硬直
# v2（用户实测：0.90s 硬直"等太久"，硬直结束前 INVULN 也在倒计时，
# 恢复行动瞬间就可能吃第二下）。动作游戏惯例：玩家硬直应明显短于
# 受击无敌，让玩家恢复行动时还保有保护窗口。
# 新平衡：硬直 0.45s（能明显感到顿挫）< 无敌 0.90s（恢复后有 0.45s
# 安全期重新站位），且击退仍在，足以脱离敌人攻击范围。
const KNOCKBACK := 15.0           # 击退距离
const INVULN_TIME := 0.90         # 受击后无敌
const MAX_HEARTS := 5

enum State { IDLE, RUN, JUMP, FALL, LAND, ATTACK, DASH, HURT, DEAD }

var state: State = State.IDLE
var facing := 1                   # 1 右 / -1 左

var _coyote := 0.0
var _jump_buffer := 0.0
var _drop_chord := false
var drop_support := preload("res://src/player/drop_support.gd").new()
var _jump_held := false
var _jump_cut_done := false
const LAND_POSE_TIME := 0.08 # Visual sampling shares the existing landing window.
var _land_timer := 0.0
var _hurt_timer := 0.0
var _invuln := 0.0
var _hearts := MAX_HEARTS

# ── 连段状态：**统一由一条链表达** ──
#
# 历史：原来轻重各有一套游标（_combo_index/_heavy_index 等 8 个变量），
# 每一处判断都要 `if is_heavy_attack: ... else: ...` 分支一次，
# 而技能树的连招判定又维护了第三份状态（_sequence）。
# 三者本质是同一个事实的三种投影。
#
# 现在全部由 ComboChain 承载：
#   · 段号        → chain.current_index("light"/"heavy")
#   · 连招        → chain.matches(pattern)
#   · 接段窗口    → chain 内部按时间戳清理
#
# 下面这些变量保留为**只读映射**，避免改动 70 处调用点；
# 写入统一走 _chain_push()。
var _chain = null                       # ComboChain 实例（见 src/player/combo_chain.gd）
var _combo_index := 0                   # 由链同步：轻攻击当前段
var _heavy_index := 0                   # 由链同步：重攻击当前段
var _combo_timer := 0.0                 # 当前段已进行时间（仍是本地计时，与链无关）
var _heavy_timer := 0.0
var _combo_idle := 0.0                  # 距上一段结束（保留给外部测试读）
var _heavy_idle := 0.0
var _combo_buffer := false              # 是否缓存了攻击输入
var _heavy_buffer := false
var is_heavy_attack := false            # 当前 ATTACK 状态属于重攻击
var _hit_this_swing := false            # 本次挥击是否已命中（避免一次判多下）
var _hit_targets: Array = []            # 本次挥击已命中的目标
var _chain_time := 0.0                  # 链的单调时钟（秒）

# 获得道具动画：独立的计时器，不占用 State
const GAIN_ANIM_DUR := 0.72
# 弹反窗口：攻击起手后的这段时间内，判定框对弹幕生效（早于伤害窗口）
const PARRY_WINDOW := 0.10
const ComboChain := preload("res://src/player/combo_chain.gd")
var _gain_anim_timer := 0.0
var _parry_window := 0.0



# 顿帧：>0 时把时间流速压到 HITSTOP_SCALE，制造命中停顿
var _hitstop := 0.0

# 闪避状态
var _dash_timer := 0.0
var _dash_cd := 0.0
var _dash_invuln := 0.0

# 全局时间缩放（子弹时间由 main 控制，这里只发信号）
signal perfect_dodge
signal hit_landed(target: Node, damage: int)
# 弹反成功：UI 据此播特效/给连击加成
signal parried(projectile: Node)
# 玩家受伤：连击条据此清零
signal damaged(amount: int)
# 空挥：一段攻击打完但没有命中任何目标
signal whiffed(heavy: bool)
# 一段攻击打完（无论命中与否）：供技能树追踪连招序列
signal attack_segment_done(heavy: bool)
# 刀光请求：由世界层 SlashLayer 接收并绘制，player 自己不画特效
signal slash_requested(origin: Vector2, deg0: float, deg1: float,
					   radius: float, color: Color, thick: float,
					   duration: float, facing: int, heavy: bool)
# 震屏请求：重攻击命中时相机抖动
signal shake_requested(amount: float, duration: float)
# 顿帧请求：把全局时间流速压低一小段
signal hitstop_requested(duration: float)

@onready var _visual: Node2D = $Visual
@onready var _anim: AnimatedSprite2D = $Visual/AnimatedSprite2D
@onready var _hitbox: Area2D = $AttackHitbox

# 每段的刀光参数：(起始角, 终止角, 半径, 粗细)
# 角度基准 0°=正右，90°=下，-90°=上
# 与 v3 四段动作一一对应（v3 动作幅度加大，半径也相应加大）：
#   1 上挑：剑沿身体竖直上撩 → 弧线从 +80° 扫到 -100°
#   2 横斩：水平横扫       → 窄而平的横弧 -30° 到 +35°
#   3 突刺：水平直刺       → 近直线，-6° 到 +6°
#   4 跳劈：腾空后下砸     → 大半径竖弧 -115° 到 +95°
const SLASH_FX := [
	Vector4(80, -100, 20, 2.4),     # 第1段 上挑
	Vector4(-30, 35, 22, 2.6),      # 第2段 横斩
	Vector4(-6, 6, 24, 2.8),        # 第3段 突刺（近直线）
	Vector4(-95, 100, 26, 3.4),     # 第4段 跳劈（头顶→身前下方）
]

var _current_anim := ""
signal technique(label: String)
const NeedleForms := preload("res://src/player/needle_routes.gd")
const NeedleFrames := preload("res://src/player/needle_frames.gd")
var current_form: Dictionary = {}
var _form_word := ""
var _form_lane := ""
var _form_air_link := false
var _jump_spent := false
var _airhop_clock := 0.0
var _form_origin_scale := Vector2.ONE
var move_name := ""

func _relics() -> Dictionary:
	var data: Variant = get_meta("iori_relic_effects",{})
	return data if data is Dictionary else {}

func _relic_scalar(key: String, low: float, high: float) -> float:
	var value: Variant = _relics().get(key,1.0)
	if not (value is float or value is int) or not is_finite(float(value)): return 1.0
	return clampf(float(value),low,high)

func _forget_form() -> void:
	_form_word = ""
	_form_lane = ""
	_form_air_link = false

func _choose_form(previous: String) -> bool:
	var air := not is_on_floor()
	var lane := "air" if air else "ground"
	var k := "H" if is_heavy_attack else "L"
	var fresh_chain := _chain_time-_last_end>COMBO_INPUT_WINDOW
	if fresh_chain or lane!=_form_lane: _forget_form()
	var candidate := _form_word+k
	# Ground: hold down for the opener only. Air: down opens directly, or
	# naturally branch from the original neutral aerial light into L/H.
	if _form_word.is_empty():
		if not _down_for_drop():
			if air and _form_air_link and previous=="浮绣" and not fresh_chain: candidate = "L"+k
			else: return false
	var row := NeedleForms.find_move(lane,candidate,patterns)
	if air and candidate=="LH" and _down_for_drop() and _relics().get("air_echo",false)==true:
		row=NeedleForms.find_move("relic","LH",patterns)
	if row.is_empty():
		_forget_form()
		return false
	_form_word = candidate
	_form_lane = lane
	current_form = row
	move_name = str(row.name)
	_strike = NeedleForms.segment(row)
	technique.emit(move_name)
	return true

var _strike := {}
var _riposte := 0.0
var _dash_cut := 0.0
var _dash_queue := 0.0
var _followup := ""
var _perfect := false
var _swing_fired := false
var _air_hits := 0
var _weave_cd := 0.0
var mend_enabled := false
var max_life := MAX_HEARTS
const SilkBridge := preload("res://src/campaign/bridge.gd")
var habitat := -1
var patterns := 0
var _air_stitch := true
var _air_wind := true
var _plunging := false
signal stitch_step(at: Vector2)
signal pulse(at: Vector2, radius: float, damage: int)
func learned(index: int) -> bool:
	return bool(patterns & (1<<index))

var _echo_t := 0.0
var _last_end := -10.0

func _ghost() -> void:
	var echo := Sprite2D.new()
	echo.texture = _anim.sprite_frames.get_frame_texture(_anim.animation,_anim.frame)
	echo.flip_h = _anim.flip_h
	echo.scale = _anim.scale
	echo.position = position + _anim.position
	echo.z_index = -1
	echo.modulate = Color(0.45,0.94,1.0,0.48)
	get_parent().add_child(echo)
	var tween := echo.create_tween()
	tween.tween_property(echo,"modulate:a",0.0,0.15)
	tween.tween_callback(echo.queue_free)

# Consuming an event in a Control does not clear Godot's polled Input state.
# Suppress only actions actually held/pressed on leaving a modal, until released.
var _blocked := {}

func suppress_modal_inputs() -> void:
	for action in ["jump","dash","attack","heavy","move_left","move_right"]:
		if Input.is_action_pressed(action) or Input.is_action_just_pressed(action):
			_blocked[action] = true

func _held(action: String) -> bool:
	return not _blocked.has(action) and Input.is_action_pressed(action)

func _fresh(action: String) -> bool:
	return not _blocked.has(action) and Input.is_action_just_pressed(action)

func move_axis() -> float:
	return (0.0 if _blocked.has("move_right") else Input.get_action_strength("move_right")) - (0.0 if _blocked.has("move_left") else Input.get_action_strength("move_left"))

func _queue_inputs() -> void:
	# Preserve the second tap if it arrives before the first cancel window.
	for key in ["attack","heavy"]:
		if _fresh(key):
			if _combo_buffer or _heavy_buffer:
				_followup = key
			else:
				_combo_buffer = key=="attack"
				_heavy_buffer = key=="heavy"
	if _fresh("dash"):
		_dash_queue = 0.11
	if _fresh("jump"):
		_jump_buffer = JUMP_BUFFER
		_drop_chord = _down_for_drop()
	_jump_held = _held("jump")



func _ready() -> void:
	# 角色物理体尺寸：48px 高、24px 宽（碰撞盒只用躯干+腿，不含头发）
	var shape := $CollisionShape2D.shape as RectangleShape2D
	if shape:
		shape.size = Vector2(24, 40)
	# 碰撞盒中心上移到腿部，让脚贴地面
	$CollisionShape2D.position = Vector2(0, -20)
	# 加入 player 组：敌人靠这个组找到玩家
	add_to_group("player")
	_hitbox.hit_landed.connect(_on_hit_landed)
	# 弹反信号转发到玩家层，供 UI 与连击条使用
	_hitbox.parried.connect(func(proj: Node) -> void:
		_riposte = 1.0 if learned(10) else 0.65
		if learned(4): proj._reflected_damage = proj.damage*4
		parried.emit(proj))

	# 初始化连段链：把各链的上限与接段窗口注入
	_chain = ComboChain.new()
	_chain.configure(COMBO_MAX, HEAVY_MAX, COMBO_INPUT_WINDOW,
					 HEAVY_INPUT_WINDOW)
	_chain_time = 0.0

	_form_origin_scale = _anim.scale
	_anim.sprite_frames = NeedleFrames.attach(_anim.sprite_frames)
	_play_anim("idle")


func _physics_process(delta: float) -> void:
	drop_support.maintain(self)
	drop_support.sample(self)
	for action in _blocked.keys():
		if not Input.is_action_pressed(action) and not Input.is_action_just_pressed(action): _blocked.erase(action)
	if state != State.DEAD and (state != State.HURT or _hurt_timer < 0.1):
		_queue_inputs()
		if _drop_chord and _jump_buffer > 0 and _down_for_drop():
			_drop_from_gallery()
	if _hitstop > 0.0:
		_tick_hitstop(delta)
		return
	_tick_timers(delta)
	_riposte = maxf(0,_riposte-delta)
	_dash_cut = maxf(0,_dash_cut-delta)
	_weave_cd = maxf(0,_weave_cd-delta)
	_anim.modulate.a = 0.54 if _invuln>0 and int(_invuln*17)%2 else 1.0
	if state in [State.DEAD, State.HURT]:
		_sample_pose("defeat" if state == State.DEAD else "hurt", 1.0 - _hurt_timer / HURT_STUN)
		velocity.y = minf(velocity.y + GRAVITY * delta, MAX_FALL)
		velocity.x = move_toward(velocity.x, 0.0, DECEL_AIR * delta)
		move_and_slide()
		return
	if _dash_queue>0 and _dash_cd<=0:
		_start_dash()
		var audio := get_tree().root.find_child("AudioMgr",true,false)
		if audio: audio.play_sfx("dash",-5)
	_dash_queue = maxf(0,_dash_queue-delta)
	if state == State.DASH:
		_update_dash(delta)
		_echo_t -= delta
		if _echo_t<=0:
			_echo_t = 0.035
			_ghost()
		move_and_slide()
		return
	var landed := not is_on_floor() and velocity.y > 80
	if state == State.ATTACK:
		_update_attack(delta)
	else:
		_handle_jump(delta)
		_handle_horizontal(delta)
	_apply_gravity(delta)
	move_and_slide()
	if is_on_floor():
		_jump_spent = false
		_airhop_clock = 0
		if _form_lane=="air": _forget_form()
		_air_hits = 0
		if _plunging and learned(5): pulse.emit(position,66.0,3)
		_plunging = false
		if not get_last_slide_collision() or not get_last_slide_collision().get_collider() is SilkBridge:
			_air_stitch = true
			_air_wind = true
		if landed and state != State.ATTACK:
			_on_landed()
	_update_state()


func _handle_horizontal(delta: float) -> void:
	var dir := move_axis()

	if absf(dir) > 0.01:
		facing = 1 if dir > 0.0 else -1
		var accel := ACCEL * (AIR_CONTROL_MUL if not is_on_floor() else 1.0)
		# 反向输入：先按 TURN_BOOST 急刹，再重新加速。没有这一步角色会「滑冰」
		if signf(velocity.x) != signf(dir) and absf(velocity.x) > 1.0:
			accel *= TURN_BOOST
		if habitat==3 and is_on_floor(): accel *= 0.65
		var terrain_speed := 0.85 if habitat==5 and is_on_floor() else 1.0
		velocity.x = move_toward(velocity.x,dir*RUN_SPEED*terrain_speed*_relic_scalar("move_scale",0.5,1.7),accel*delta)
	else:
		var decel := DECEL_GROUND if is_on_floor() else DECEL_AIR
		if habitat==3 and is_on_floor(): decel *= 0.29
		velocity.x = move_toward(velocity.x, 0.0, decel * delta)


func _down_for_drop() -> bool:
	return _held("ui_down") or _held("pad_down") or _held("drop_down")

func _drop_from_gallery() -> void:
	if not drop_support.begin(self): return
	_jump_buffer = 0
	_drop_chord = false
	_coyote = 0
	_jump_spent = true # Intentional drop is not a new jump or an implicit bounce.
	velocity.y = maxf(velocity.y,78)
	_jump_cut_done = true

## External traversal impulses are independent of the optional short-hop button release.
func launch_from_field(speed: float) -> void:
	velocity.y = -absf(speed)
	_jump_cut_done = true
	_coyote = 0.0
	state = State.JUMP

func _handle_jump(delta: float) -> void:
	if _jump_buffer > 0 and _drop_chord and _down_for_drop() and not is_on_floor() and velocity.y > 0:
		if drop_support.approaching(self,minf(12.0,velocity.y * _jump_buffer)): return
	var can_jump := is_on_floor() or _coyote > 0.0
	if _jump_buffer>0 and not can_jump and not _jump_spent and not _drop_chord:
		_jump_spent = true
		_airhop_clock = 0.23
		if learned(2) and _air_stitch:
			_air_stitch = false
			stitch_step.emit(position+Vector2(0,3))
		technique.emit("踏空")
		can_jump = true
	if _jump_buffer > 0.0 and can_jump:
		velocity.y = JUMP_VELOCITY * (0.90 if _airhop_clock>0 else 1.0)
		_jump_buffer = 0.0
		_coyote = 0.0
		_jump_cut_done = false
		state = State.JUMP

	# 提前松键 → 小跳。只在松开的**那一帧**截断一次，
	# 若每帧都乘系数会把上升速度持续打成 0，跳跃高度几乎归零。
	if velocity.y < 0.0 and not _jump_held and not _jump_cut_done:
		velocity.y *= JUMP_CUT_MUL
		_jump_cut_done = true
	# delta 未在本函数用到，保留参数以对齐调用约定
	if delta < 0.0:
		pass


func _apply_gravity(delta: float) -> void:
	var mul := GRAVITY_RISE_MUL if velocity.y < 0.0 else GRAVITY_FALL_MUL
	if state==State.ATTACK and _form_lane=="air" and not current_form.is_empty(): mul *= 0.46
	if habitat==4: mul *= 0.68
	if habitat==7 and velocity.y>0: mul *= 0.74
	velocity.y = minf(velocity.y + GRAVITY * mul * delta, MAX_FALL)
	if is_on_floor() and velocity.y>=0:
		_coyote = COYOTE_TIME


# ────────────────────── 攻击连段（轻攻击 + 重攻击） ──────────────────────

func _current_seg() -> Dictionary:
	"""取当前段的参数表，轻/重共用同一套推进逻辑。"""
	if not _strike.is_empty(): return _strike
	return HEAVY_COMBO[_heavy_index] if is_heavy_attack else COMBO[_combo_index]


func _set_attack_timer(t: float) -> void:
	if is_heavy_attack:
		_heavy_timer = t
	else:
		_combo_timer = t


func _get_attack_timer() -> float:
	return _heavy_timer if is_heavy_attack else _combo_timer


func _update_attack(delta: float) -> void:
	var seg := _current_seg()
	var t := _get_attack_timer()+delta
	_set_attack_timer(t)
	var progress := t/float(seg.dur)
	var hit := t>=float(seg.hit_on) and t<=float(seg.hit_off)
	if hit and not _swing_fired:
		_swing_fired = true
		_fire_slash_fx()
		velocity.x = facing * float(seg.lunge)*5.0
		var audio := get_tree().root.find_child("AudioMgr",true,false)
		if audio: audio.play_sfx("swing_heavy" if is_heavy_attack else "swing_light")
		if not current_form.is_empty():
			var profile := NeedleForms.profile(current_form)
			if _form_lane=="air":
				# A bounded air chain, never an infinite hover for repeating its opener.
				if _air_hits<5 or float(profile.vy)>0:
					velocity.y=float(profile.vy) if profile.vy!=0 else minf(velocity.y,10.0)
				_air_hits+=1
			elif float(profile.vy)<0 and NeedleForms.find_move("ground",_form_word+"L",patterns).is_empty() and NeedleForms.find_move("ground",_form_word+"H",patterns).is_empty():
				velocity.y=float(profile.vy)
		elif move_name == "挑月":
			velocity.y = -280
		elif move_name == "落针":
			velocity.y = 385
			_plunging = true
		elif move_name=="返照" and learned(9):
			pulse.emit(position,56,3)
		elif not is_on_floor() and _air_hits<3:
			velocity.y = minf(velocity.y,0.0)
			_air_hits += 1
	var drift := move_axis() * (42 if is_on_floor() else 86)
	velocity.x = move_toward(velocity.x,drift,DECEL_AIR*delta)
	var opened: bool = hit and not _hitbox.can_strike
	_hitbox.can_strike = hit
	_hitbox.can_parry = _parry_window>0
	if _hitbox.active != (hit or _hitbox.can_parry):
		_hitbox.set_active(hit or _hitbox.can_parry)
	elif opened:
		_hitbox._scan_overlaps()
	_animate_attack(progress)
	var mixed := _combo_buffer if is_heavy_attack else _heavy_buffer
	var held := _held("heavy" if is_heavy_attack else "attack")
	var last := _heavy_index==HEAVY_MAX-1 if is_heavy_attack else _combo_index==COMBO_MAX-1
	var follow := mixed or ((held or _heavy_buffer or _combo_buffer) and not last)
	var cancel := 0.66 if is_heavy_attack else 0.56
	if is_heavy_attack and not mixed: cancel = 0.84
	if not current_form.is_empty():
		cancel = float(seg.cancel)
		follow = _combo_buffer or _heavy_buffer # deliberate branch, not an alias selected by holding
	var jump_cancel := _jump_buffer>0 and progress>=0.48 and ((is_on_floor() and _hit_this_swing) or (not is_on_floor() and not _jump_spent and not _drop_chord))
	if progress<1 and not jump_cancel and not (follow and progress>=cancel):
		return
	_last_end = _chain_time
	_hitbox.set_active(false)
	_hitbox.can_strike = false
	if not _hit_this_swing: whiffed.emit(is_heavy_attack)
	attack_segment_done.emit(is_heavy_attack)
	state = State.IDLE
	_set_attack_timer(0)
	var was_heavy := is_heavy_attack
	is_heavy_attack = false
	if jump_cancel:
		_handle_jump(delta)
	elif not current_form.is_empty():
		if _heavy_buffer: start_heavy_attack()
		elif _combo_buffer: start_attack()
	elif was_heavy and not mixed:
		_try_next_heavy()
	elif _heavy_buffer:
		start_heavy_attack()
	elif _combo_buffer or (not was_heavy and held and not mixed):
		start_attack()

func _sync_from_chain() -> void:
	"""把链里的段号同步到兼容变量。

	兼容层存在的唯一原因：文件里还有 70 处引用 _combo_index/_heavy_index。
	统一在这里写回，保证读到的永远是链的当前真相。
	"""
	_combo_index = _chain.current_index(ComboChain.KIND_LIGHT)
	_heavy_index = _chain.current_index(ComboChain.KIND_HEAVY)


func _chain_push(kind: String) -> int:
	"""把一次动作推进链，返回段号。"""
	if _chain_time-_last_end>(HEAVY_INPUT_WINDOW if _chain.last_kind()=="heavy" else COMBO_INPUT_WINDOW): _chain.clear()
	# 连段按收招后的空闲时间计时，蓄力和命中停顿不吃窗口。
	var idx: int = _chain.push(kind, _chain_time,true)
	_sync_from_chain()
	return idx


func _try_next_heavy() -> bool:
	if _chain.current_index(ComboChain.KIND_HEAVY)>=HEAVY_MAX-1:
		_heavy_buffer = false
		_heavy_index = 0
		return false
	if not _heavy_buffer and not _held("heavy"): return false
	start_heavy_attack()
	return true

func _choose_technique() -> void:
	var previous := move_name
	current_form = {}
	_strike = {}
	move_name = ""
	if _riposte<=0 and _dash_cut<=0 and _choose_form(previous): return
	_forget_form()
	# 按优先级处理，较长的配方不会被短后缀抢走。
	if _riposte>0:
		move_name = "返照"
		_riposte = 0
		_dash_cut = 0
		_invuln = maxf(_invuln,0.22)
	elif _dash_cut>0:
		move_name = "穿梭"
		_dash_cut = 0
	elif _chain.matches(["light","light","light","heavy"]):
		return
	elif _chain.matches(["heavy","light","heavy"]):
		move_name = "补幕" if mend_enabled and _weave_cd<=0 else "断经"
	elif _chain.matches(["light","light","heavy"]):
		move_name = "挑月"
	elif not is_on_floor() and is_heavy_attack:
		move_name = "落针"
	elif _chain.matches(["heavy","light"]):
		move_name = "引线"
	elif _chain.matches(["light","heavy"]):
		move_name = "飞梭"
	elif not is_on_floor():
		move_name = "浮绣"
		_form_lane = "air"
		_form_air_link = true
	else:
		return
	# 时长、出手、收刀、伤害、前移、判定框。
	var recipes := {
		"挑月":[0.34,0.09,0.25,6,15,Vector4(46,66,16,-24)],
		"落针":[0.31,0.04,0.27,7,9,Vector4(58,55,6,-8)],
		"浮绣":[0.22,0.04,0.17,3,19,Vector4(44,44,13,-19)],
		"返照":[0.26,0.035,0.18,9,38,Vector4(72,48,21,-22)],
		"引线":[0.24,0.06,0.18,3,6,Vector4(78,42,31,-19)],
		"穿梭":[0.24,0.045,0.17,5,42,Vector4(60,40,18,-20)],
		"飞梭":[0.35,0.12,0.23,5,48,Vector4(50,40,21,-20)],
		"断经":[0.46,0.17,0.31,9,20,Vector4(84,60,8,-23)],
		"补幕":[0.46,0.17,0.31,9,20,Vector4(84,60,8,-23)]
	}
	var a: Array = recipes[move_name]
	_strike = {"dur":a[0],"hit_on":a[1],"hit_off":a[2],"dmg":a[3],"lunge":a[4],"box":a[5]}
	technique.emit(move_name)


func _begin_swing() -> void:
	_gain_anim_timer = 0
	_swing_fired = false
	_combo_buffer = _followup=="attack"
	_heavy_buffer = _followup=="heavy"
	_followup = ""
	var dir := move_axis()
	if absf(dir)>0.1: facing = int(signf(dir))
	_anim.flip_h = facing<0
	_choose_technique()
	var seg: Dictionary = _current_seg()
	state = State.ATTACK
	_set_attack_timer(0.0)
	_combo_idle = 0.0
	_heavy_idle = 0.0
	_hit_this_swing = false
	_hit_targets.clear()
	_hitbox.damage = int(seg["dmg"])

	var box: Vector4 = seg["box"]
	_hitbox.set_reach(box.x, box.y, box.z * facing, box.w)

	# 前冲。重攻击冲得更远，但重攻击的 lunge 值本身已经更大，
	# 这里用不同的系数保持手感区分：
	#   轻攻击 ×6（起步快、位移短）
	#   重攻击 ×4（起步稍慢、但基数大，整体位移更远）
	_parry_window = PARRY_WINDOW
	_play_attack_anim()


const HEAVY_SLASH_FX := [
	Vector4(-70, 75, 32, 5.0),      # 第1段 蓄力横扫：大横弧
	Vector4(85, -105, 30, 5.5),     # 第2段 上挑重斩：从下扫到头顶
	Vector4(-115, 100, 36, 7.0),    # 第3段 泰山压顶：最大竖弧
]


func _fire_slash_fx() -> void:
	# 刀光由世界层的 SlashLayer 绘制（见 src/world/slash_sprite.gd）。
	# 不画进角色帧、也不做 Player 子节点：前者会覆盖角色像素，
	# 后者受 flip_h 和父变换影响，位置会错乱。
	var fx: Vector4
	var color: Color
	var duration: float

	if is_heavy_attack:
		fx = HEAVY_SLASH_FX[_heavy_index]
		# 重攻击用更暖的橙金色，第3段用高饱和红强调终结感
		color = Color("#FFB04A") if _heavy_index < HEAVY_MAX - 1 else Color("#FF5A6E")
		duration = 0.30          # 比轻攻击（0.16）挂得更久，视觉更有分量
	else:
		fx = SLASH_FX[_combo_index]
		color = Color("#B9F2FF")
		if _combo_index == COMBO_MAX - 1:
			color = Color("#FF7A9C")
		duration = 0.16

	if not current_form.is_empty():
		var pf:=NeedleForms.profile(current_form)
		var ext:Vector4=_strike.box
		fx=Vector4(float(pf.arc[0]),float(pf.arc[1]),maxf(ext.x*0.68,18.0),3.4 if is_heavy_attack else 2.3)
	# 弧心：角色身前、躯干中部高度。
	var origin := global_position + Vector2(4.0 * facing, -22.0)
	slash_requested.emit(origin, fx.x, fx.y, fx.z, color, fx.w, duration, facing, is_heavy_attack)

	# 重攻击额外叠一层「残影」：同一道弧、更大的半径、更低的透明度，
	# 在视觉上做出双层刀光，比单纯加粗更有层次。
	if is_heavy_attack:
		var ghost_origin := origin + Vector2(-6.0 * facing, -2.0)
		slash_requested.emit(ghost_origin, fx.x * 0.85, fx.y * 0.85,
							 fx.z * 1.22, Color(color.r, color.g, color.b, 0.45),
							 fx.w * 0.7, duration * 1.35, facing, true)


func start_attack() -> void:
	if state in [State.ATTACK, State.DASH, State.HURT, State.DEAD]: return
	is_heavy_attack = false
	_combo_index = _chain_push(ComboChain.KIND_LIGHT)
	_begin_swing()


func play_gain_anim() -> void:
	"""播放"获得道具"动画（抬手接住）。

	用独立的状态位而不是 State 枚举：这只是一个**表现层动画**，
	不应该阻塞移动/攻击逻辑。如果塞进状态机，玩家在原地看动画时
	会有"输入没反应"的卡顿感。
	"""
	if state in [State.DEAD, State.HURT, State.DASH, State.ATTACK]:
		return
	if _anim == null or not _anim.sprite_frames.has_animation("gain"):
		return
	_gain_anim_timer = GAIN_ANIM_DUR
	_sample_pose("gain", 0.0)


# ─────────────── 存档接口 ───────────────

func to_save_dict() -> Dictionary:
	"""导出可存档的状态。"""
	return {
		"hearts": _hearts,
		"max_hearts": max_life,
		"player_pos": [global_position.x, global_position.y],
	}


func from_save_dict(d: Dictionary) -> void:
	"""从存档恢复状态。缺字段就用默认值，不报错。"""
	_hearts = clampi(int(d.get("hearts", MAX_HEARTS)), 1, max_life)
	_invuln = 0.0
	_hurt_timer = 0.0
	_forget_form()
	current_form={}
	_strike={}
	move_name=""
	_airhop_clock=0.0
	_jump_spent=false
	_combo_buffer=false
	_heavy_buffer=false
	_followup=""
	_jump_buffer=0.0
	if _chain!=null: _chain.clear()
	if is_instance_valid(_hitbox):
		_hitbox.can_strike=false
		_hitbox.can_parry=false
		_hitbox.set_active(false)
	state = State.IDLE
	velocity = Vector2.ZERO
	# 位置由调用方设置（它可能还要处理相机跟随）
	queue_redraw()


func try_parry_incoming(proj: Node) -> bool:
	"""弹幕击中玩家前的最后一刻询问：现在能不能弹反？

	返回 true 表示已弹反（弹幕应继续飞行，不结算伤害）。

	**为什么由弹幕来问**：见 projectile.gd 里 _handle_hit 的注释 ——
	Area2D 之间的信号顺序不可靠，弹幕往往先撞到玩家就自毁了。
	把判断权放在弹幕结算前，才能保证弹反一定有机会触发。
	"""
	if _parry_window <= 0.0:
		return false
	var hb = _hitbox
	if hb == null or not hb.has_method("_try_parry"):
		return false
	return bool(hb._try_parry(proj))


func get_chain():
	"""暴露连段链给技能树读 —— 保证"连段推进"和"连招判定"是同一份状态。"""
	return _chain


func get_combo_index() -> int:
	return _combo_index


func get_heavy_index() -> int:
	return _heavy_index


func start_heavy_attack() -> void:
	if state in [State.ATTACK, State.DASH, State.HURT, State.DEAD]: return
	is_heavy_attack = true
	_heavy_index = _chain_push(ComboChain.KIND_HEAVY)
	_begin_swing()


func is_heavy() -> bool:
	return state == State.ATTACK and is_heavy_attack


func is_attacking() -> bool:
	return state == State.ATTACK


func _on_hit_landed(target: Node, damage: int, _from_x: float) -> void:
	if not _hit_this_swing:
		_hit_this_swing = true
	# 同一次挥击对同一目标只算一次
	if target in _hit_targets:
		return
	_hit_targets.append(target)
	if learned(6) and not is_heavy_attack and _combo_index==3: _dash_cd = 0
	if move_name=="补幕" and _weave_cd<=0 and target.is_in_group("enemy"):
		heal(1)
		_weave_cd = 5 if learned(8) else 8
	if target.has_method("displace"):
		var impulse:=move_name
		if not current_form.is_empty():
			if current_form.profile in ["hook","pull","reel"]: impulse="引线"
			if current_form.profile in ["rise","vault","airrise"]: impulse="挑月"
		target.displace(impulse,global_position.x)

	if target.has_method("take_hit"):
		target.take_hit(damage, global_position.x)
	elif target.has_method("take_damage"):
		target.take_damage(damage, global_position.x)
	hit_landed.emit(target, damage)
	_emit_hit_feedback()


func _emit_hit_feedback() -> void:
	"""命中反馈：顿帧 + 震屏。

	轻攻击给短顿帧、轻震屏；重攻击用段参数里配的 hitstop/shake，
	数值明显更大 —— 这是「重」最重要的手感来源，比伤害数字有用得多。
	"""
	if not current_form.is_empty():
		_hitstop=maxf(_hitstop,float(_strike.hitstop))
		hitstop_requested.emit(float(_strike.hitstop))
		shake_requested.emit(float(_strike.shake),0.12)
	elif is_heavy_attack:
		var seg: Dictionary = HEAVY_COMBO[_heavy_index]
		var stop: float = float(seg.get("hitstop", 0.08))
		var shake: float = float(seg.get("shake", 2.5))
		_hitstop = maxf(_hitstop, minf(stop,0.085))
		hitstop_requested.emit(stop)
		shake_requested.emit(shake, 0.18)
	else:
		# 轻攻击：极短的顿帧，只够"顿一下"
		_hitstop = maxf(_hitstop, 0.032)
		hitstop_requested.emit(0.04)
		shake_requested.emit(1.2, 0.10)


func get_hitstop() -> float:
	return _hitstop


func _tick_hitstop(delta: float) -> void:
	_hitstop = maxf(_hitstop - delta, 0.0)


# ────────────────────────────── 闪避 ──────────────────────────────

func start_dash() -> void:
	"""供外部/测试调用：立即发起闪避（忽略冷却）。"""
	if state == State.HURT or state == State.DEAD:
		return
	_start_dash()


func _start_dash() -> void:
	_gain_anim_timer = 0.0
	_parry_window = 0
	_perfect = false
	_dash_queue = 0
	_echo_t = 0
	_chain.clear()
	state = State.DASH
	_dash_timer = DASH_DURATION
	_dash_cd = DASH_COOLDOWN * _relic_scalar("dash_cooldown_scale",0.45,1.65) + DASH_DURATION
	_forget_form()
	_dash_invuln = DASH_INVULN
	if learned(7) and _air_wind and not is_on_floor():
		_air_stitch = true
		_air_wind = false
	_hitbox.set_active(false)

	# 有方向输入时按方向闪，否则按朝向
	var dir := move_axis()
	if absf(dir) > 0.01:
		facing = 1 if dir > 0.0 else -1
	velocity = Vector2(facing * DASH_SPEED, 0.0)

	_anim.flip_h = facing<0
	_play_anim("dash")
	_anim.frame = 0


func _update_dash(delta: float) -> void:
	_dash_timer -= delta
	# 冲刺中途快速衰减速度，形成「一冲即停」的手感
	velocity.x = move_toward(velocity.x, 0.0, DASH_SPEED * 3.0 * delta)
	velocity.y = 0.0     # 闪避期间不受重力，水平位移更干净

	# 动画按进度切帧
	var p := 1.0 - clampf(_dash_timer / DASH_DURATION, 0.0, 1.0)
	var f := mini(int(p * DASH_FRAMES), DASH_FRAMES - 1)
	_anim.frame = f
	_anim.pause()

	if _dash_timer <= 0.0:
		state = State.IDLE
		_dash_timer = 0.0
		_dash_cut = 0.21
		_combo_idle = 999.0


func is_dashing() -> bool:
	return state == State.DASH


func is_dash_invulnerable() -> bool:
	return _dash_invuln > 0.0


# ────────────────────────────── 状态 ──────────────────────────────

func _tick_timers(delta: float) -> void:
	# 链的单调时钟：用于按时间戳清理超窗元素
	_chain_time += delta
	_airhop_clock=maxf(_airhop_clock-delta,0.0)
	# 获得道具动画：独立推进，优先级高于常规动画
	if _gain_anim_timer > 0.0:
		_gain_anim_timer = maxf(_gain_anim_timer - delta, 0.0)
		if _gain_anim_timer > 0.0:
			_sample_pose("gain", 1.0 - _gain_anim_timer / GAIN_ANIM_DUR)
		else:
			_current_anim = "" # Let the real locomotion state resume, including a held run.

	_parry_window = maxf(_parry_window - delta, 0.0)

	_coyote = maxf(_coyote - delta, 0.0)
	_jump_buffer = maxf(_jump_buffer - delta, 0.0)
	_invuln = maxf(_invuln - delta, 0.0)
	_dash_cd = maxf(_dash_cd - delta, 0.0)
	_dash_invuln = maxf(_dash_invuln - delta, 0.0)
	if state != State.ATTACK:
		_combo_idle += delta
		_heavy_idle += delta
	# 顿帧倒计时（无论什么状态都要推进，否则会卡住）
	if _land_timer > 0.0:
		_land_timer -= delta
	if _hurt_timer > 0.0:
		_hurt_timer -= delta
		if _hurt_timer <= 0.0:
			state = State.IDLE
			if not _heavy_buffer and _held("attack"):
				_combo_buffer = true


func _update_state() -> void:
	# 朝向每帧都跟手，不能只在状态切换时更新（否则待机转身不生效）
	_anim.flip_h = facing < 0

	if state == State.ATTACK or state == State.HURT or state == State.DEAD \
			or state == State.DASH:
		return

	# 非攻击状态时，缓存的攻击输入在这里消费。
	# **重攻击优先**：玩家同时按住轻重时，「更重的那一下」是更明确的意图，
	# 而且重攻击打不出来会让玩家觉得按键没响应。
	if _heavy_buffer:
		_heavy_buffer = false
		start_heavy_attack()
		return

	if _combo_buffer:
		_combo_buffer = false
		start_attack()
		return

	if is_on_floor():
		if _land_timer > 0.0:
			state = State.LAND
		elif absf(velocity.x) > 4.0:
			state = State.RUN
		else:
			state = State.IDLE
	else:
		state = State.JUMP if velocity.y < 0.0 else State.FALL

	_sync_animation()


func _sync_animation() -> void:
	# 获得道具动画期间不覆盖它的帧
	if _gain_anim_timer > 0.0:
		return
	if _airhop_clock>0 and state in [State.JUMP,State.FALL]:
		_sample_pose("form_hop",1.0-_airhop_clock/0.23)
		return
	match state:
		State.RUN:
			_play_anim("run")
		State.JUMP:
			_play_anim("jump")
			_anim.frame = clampi(int((velocity.y+360)/128),0,2)
			_anim.pause()
		State.FALL:
			_play_anim("jump")
			_anim.frame = clampi(3+int(velocity.y/125),3,5)
			_anim.pause()
		State.LAND:
			_sample_pose("land", 1.0 - _land_timer / LAND_POSE_TIME)
		_:
			_play_anim("idle")


func _play_attack_anim() -> void:
	if not current_form.is_empty():
		_sample_pose("form_"+str(current_form.id),0)
		return
	_anim.scale=_form_origin_scale
	var anim_name: String
	if is_heavy_attack:
		anim_name = "heavy%d" % (_heavy_index + 1)
	else:
		anim_name = "atk%d" % (_combo_index + 1)
	_current_anim = anim_name
	if _anim.sprite_frames.has_animation(anim_name):
		_anim.play(anim_name)
		_anim.pause()
		_anim.frame = 0


func _animate_attack(progress: float) -> void:
	if not current_form.is_empty():
		var on:float=float(_strike.hit_on)/float(_strike.dur)
		var off:float=float(_strike.hit_off)/float(_strike.dur)
		var cel:=0 if progress<on*0.40 else 1 if progress<on else 2 if progress<(on+off)*0.5 else 3 if progress<off else 4 if progress<0.86 else 5
		_anim.pause()
		_anim.frame=cel
		return
	if is_heavy_attack:
		_animate_heavy(progress)
		return
	# 轻攻击 6 帧：0 蓄势 / 1 起手 / 2 加速 / 3 命中 / 4 收势 / 5 回位
	# 命中帧（3）要落在 COMBO 的 hit_on..hit_off 窗口内，
	# 否则会出现「动画已经打完了判定才开」的错位感。
	var f := 0
	if progress >= 0.88:
		f = 5
	elif progress >= 0.72:
		f = 4
	elif progress >= 0.42:
		f = 3
	elif progress >= 0.26:
		f = 2
	elif progress >= 0.12:
		f = 1
	_anim.pause()
	_anim.frame = f


func _animate_heavy(progress: float) -> void:
	"""重攻击 8 帧：0 起势 / 1-2 长蓄力 / 3 加速 / 4 命中 / 5 余震 / 6 收势 / 7 回位。

	与轻攻击相比，蓄力占的比例明显更大（0~0.40 都还在准备），
	这是「重」的时间感来源；命中帧落在 hit_on（0.20~0.34）之后，
	保证「看到蓄力 → 打出去」的因果清晰。
	"""
	var f := 0
	if progress >= 0.90:
		f = 7
	elif progress >= 0.78:
		f = 6
	elif progress >= 0.62:
		f = 5
	elif progress >= 0.40:
		f = 4
	elif progress >= 0.28:
		f = 3
	elif progress >= 0.18:
		f = 2
	elif progress >= 0.08:
		f = 1
	_anim.pause()
	_anim.frame = f


# Drive short, non-looping poses by the existing gameplay clock rather than
# their default playback rate. Physics, input buffering and hit windows stay independent.
func _sample_pose(clip: String, progress: float) -> void:
	_play_anim(clip)
	if _anim.animation != clip:
		return
	var count := _anim.sprite_frames.get_frame_count(clip)
	_anim.pause()
	_anim.frame = clampi(int(clampf(progress, 0.0, 1.0) * count), 0, count - 1)


func _play_anim(name: String) -> void:
	_anim.scale=_form_origin_scale * (3.0 if name.begins_with("form_") else 1.0)
	if _current_anim == name and _anim.animation == name:
		return
	_current_anim = name
	if not _anim.sprite_frames.has_animation(name):
		return
	_anim.play(name)


func _on_landed() -> void:
	_land_timer = LAND_POSE_TIME
	state = State.LAND


func take_damage(amount: int, from_x: float) -> void:
	# 闪避无敌帧：完全免疫
	if _dash_invuln > 0.0:
		return
	if _invuln > 0.0 or state == State.DEAD:
		return

	_parry_window = 0
	_hitbox.active = false
	_hitbox.set_deferred("monitoring",false)
	_hitbox.get_node("CollisionShape2D").set_deferred("disabled",true)
	_combo_buffer = false
	_heavy_buffer = false
	_dash_queue = 0
	_followup = ""
	_chain.clear()
	_forget_form()
	current_form={}
	_strike={}
	move_name=""
	_airhop_clock=0.0
	_hitbox.can_strike=false
	_hitbox.can_parry=false
	_hearts -= amount
	_invuln = INVULN_TIME
	damaged.emit(amount)
	_hurt_timer = HURT_STUN
	state = State.HURT
	_gain_anim_timer = 0.0
	_sample_pose("hurt", 0.0)

	# 受击音效
	var audio := get_tree().root.find_child("AudioMgr", true, false)
	if audio != null:
		audio.play_sfx("hurt_player", -3.0)

	var dir := signf(global_position.x - from_x)
	if dir == 0.0:
		dir = -facing
	velocity.x = dir * KNOCKBACK * 10.0
	velocity.y = -120.0

	if _hearts <= 0:
		_hearts = 0
		state = State.DEAD
		_sample_pose("defeat", 0.0)


func try_perfect_dodge() -> bool:
	"""由外部在即将受击时调用：若正在闪避则判定完美闪避。"""
	if _dash_invuln > 0.0:
		if not _perfect:
			_perfect = true
			if learned(3): _dash_cd = 0
			_riposte = 1.0 if learned(10) else 0.6
			perfect_dodge.emit()
		return true
	return false


func heal(amount: int) -> void:
	_hearts = mini(_hearts + amount, max_life)


func get_hearts() -> int:
	return _hearts


func is_invulnerable() -> bool:
	return _invuln > 0.0 or _dash_invuln > 0.0
