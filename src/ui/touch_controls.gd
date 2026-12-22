extends Control
## 触屏虚拟按键：**默认隐藏**，需要显式开启
##
## 为什么默认隐藏
## ──────────────
## 原来用 DisplayServer.is_touchscreen_available() 自动判断，但实测
## **桌面浏览器里这个函数也会返回 true**（web 平台的触摸能力上报不可靠），
## 结果电脑上一直显示一堆按键，看着很冗余。
## 现在改为默认关闭，三种方式打开：
##   1. URL 参数：?touch=1（网页版用这个，手机上可收藏带参数的链接）
##   2. 命令行参数：--touch（本地调试）
##   3. 运行时快捷键：F2 切换（任何平台都能现场开关）
##
## 其余设计要点
## ──────────────
## 1. **不改 InputMap 语义**：虚拟按键直接 press/release 已有的 action，
##    所以 player.gd 的手感代码一行都不用改，桌面/手机跑同一套逻辑。
## 2. **视口只有 480x270**，按钮必须够大才好点，同时半透明不挡画面。
## 3. **多点触控**：每个按钮独立追踪 touch index，否则「按住左移 + 点攻击」
##    会有一方被吞。

const ACTION_LEFT := "move_left"
const ACTION_RIGHT := "move_right"
const ACTION_JUMP := "jump"
const ACTION_ATTACK := "attack"
const ACTION_DASH := "dash"
const ACTION_HEAVY := "heavy"

# 按钮视觉参数
const Copper := preload("res://src/ui/copper_ui.gd")
const GameFont := preload("res://src/ui/game_font.gd")
const TOUCH_LABEL := {"jump":"跳","attack":"攻","dash":"闪","heavy":"重"}

# 切换开关的快捷键
const TOGGLE_KEY := KEY_F2

var _buttons: Array[Dictionary] = []
var _touch_map := {}          # touch_index -> button id


func _ready() -> void:
	# 铺满整个视口，保证在任意分辨率下坐标都对
	set_anchors_preset(Control.PRESET_FULL_RECT)
	# 只设锚点不够：offset 会保留原值，Control 尺寸可能变成 (0,0)，
	# 导致 draw_* 被裁剪。必须显式清零。
	offset_left = 0
	offset_top = 0
	offset_right = 0
	offset_bottom = 0
	mouse_filter = Control.MOUSE_FILTER_IGNORE

	_build_buttons()

	# 默认隐藏；只有显式开启才显示
	visible = _want_visible()
	if visible:
		print("触屏按键已开启（%s）" % _why_visible())
		queue_redraw()


# ───────────────────── 显示开关 ─────────────────────

func _want_visible() -> bool:
	return _has_args_flag() or _has_url_flag()


func _has_args_flag() -> bool:
	return "--touch" in OS.get_cmdline_user_args()


func _has_url_flag() -> bool:
	# 网页版：从 URL 查询串里读 touch=1 / touch=true
	if not OS.has_feature("web"):
		return false
	var q := str(JavaScriptBridge.eval(
		"(function(){var m=location.search.match(/[?&]touch=([^&]*)/); return m?m[1]:'';})()",
		true))
	return q == "1" or q.to_lower() == "true" or q == "yes"


func _why_visible() -> String:
	if _has_args_flag():
		return "命令行 --touch"
	return "URL ?touch=1"


func toggle() -> void:
	visible = not visible
	# 关闭时释放所有按住的 action，避免角色一直往一个方向跑
	if not visible:
		_release_all()
	print("触屏按键：%s" % ("显示" if visible else "隐藏"))
	queue_redraw()


func _release_all() -> void:
	for b in _buttons:
		if b["pressed"]:
			b["pressed"] = false
			Input.action_release(b["action"])
	_touch_map.clear()


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo:
		if event.keycode == TOGGLE_KEY:
			toggle()
			get_viewport().set_input_as_handled()


func _build_buttons() -> void:
	# Seven existing actions. Two edge clusters leave combat and telegraphs unobstructed.
	_add("left", ACTION_LEFT, Vector2(26,231)/Vector2(480,270),18.0)
	_add("right", ACTION_RIGHT, Vector2(69,231)/Vector2(480,270),18.0)
	_add("down","ui_down",Vector2(47,191)/Vector2(480,270),17.0)
	_add("jump", ACTION_JUMP, Vector2(449,231)/Vector2(480,270),18.0)
	_add("attack", ACTION_ATTACK, Vector2(406,231)/Vector2(480,270),18.0)
	_add("dash", ACTION_DASH, Vector2(449,188)/Vector2(480,270),18.0)
	_add("heavy", ACTION_HEAVY, Vector2(406,188)/Vector2(480,270),18.0)

func _add(id: String, action: String, anchor: Vector2, radius: float) -> void:
	_buttons.append({
		"id": id,
		"action": action,
		"anchor": anchor,     # 相对视口的比例坐标
		"r": radius,          # 半径（视口像素）
		"pressed": false,
	})


func _viewport_size() -> Vector2:
	# 用项目的基准视口尺寸做坐标基准，这样在任意窗口尺寸下比例一致
	return get_viewport_rect().size


func _button_center(b: Dictionary) -> Vector2:
	var vs := _viewport_size()
	var a: Vector2 = b["anchor"]
	return Vector2(vs.x * a.x, vs.y * a.y)


func _hit_test(pos: Vector2) -> Dictionary:
	# 从后往前测，后加的（攻击键）优先
	for i in range(_buttons.size() - 1, -1, -1):
		var b: Dictionary = _buttons[i]
		var c := _button_center(b)
		var r: float = b["r"] * (_viewport_size().y / 270.0)
		# 命中区比视觉半径大 15%，拇指点偏一点也能触发
		if pos.distance_to(c) <= r * 1.15:
			return b
	return {}


# ───────────────────────── 触摸事件 ─────────────────────────

func _input(event: InputEvent) -> void:
	if not visible: return
	if event is InputEventScreenTouch:
		var e := event as InputEventScreenTouch
		var previous := _touch_map.has(e.index)
		var hit := _hit_test(make_input_local(e).position) if e.pressed and not e.canceled else {}
		if not previous and hit.is_empty(): return
		_track_touch(e.index,hit)
		get_viewport().set_input_as_handled()
	elif event is InputEventScreenDrag:
		var d := event as InputEventScreenDrag
		var previous := _touch_map.has(d.index)
		var hit := _hit_test(make_input_local(d).position)
		if not previous and hit.is_empty(): return
		_track_touch(d.index,hit)
		get_viewport().set_input_as_handled()

func _track_touch(index: int,hit: Dictionary) -> void:
	if hit.is_empty(): _touch_map.erase(index)
	else: _touch_map[index]=hit["id"]
	# One lifted finger must not release the other finger on the same button.
	var held := _touch_map.values()
	for button in _buttons:
		_set_pressed(button,button["id"] in held)

func _set_pressed(b: Dictionary, on: bool) -> void:
	if b["pressed"] == on:
		return
	b["pressed"] = on
	var action: String = b["action"]
	if on:
		Input.action_press(action)
	else:
		Input.action_release(action)
	queue_redraw()


# ───────────────────────── 绘制 ─────────────────────────

func _draw() -> void:
	if not visible: return
	var scale_k := _viewport_size().y / 270.0
	var font := GameFont.get_font()
	for b in _buttons:
		var c := _button_center(b)
		var r: float = b["r"] * scale_k
		var pressed: bool = b["pressed"]
		var edge := Copper.GOLD if pressed else Copper.EDGE
		draw_circle(c,r,Color(Copper.ACTIVE,.92) if pressed else Color(Copper.COAL,.76))
		draw_arc(c,r,0.0,TAU,28,edge,1.25*scale_k)
		if pressed: draw_arc(c,r-2.7*scale_k,0.0,TAU,28,Copper.CREAM,1.0)
		var id: String = b["id"]
		if TOUCH_LABEL.has(id):
			Copper.label(self,font,TOUCH_LABEL[id],c.x-r,c.y+4*scale_k,roundi(12*scale_k),Copper.CREAM,r*2.0)
		else:
			var direction := Vector2(-1,0) if id=="left" else Vector2(1,0) if id=="right" else Vector2(0,1)
			var across := direction.orthogonal()
			var tip := c+direction*r*.36
			var stem := c-direction*r*.26
			draw_colored_polygon(PackedVector2Array([tip,stem+across*r*.25,stem-across*r*.25]),Copper.CREAM)

func _notification(what: int) -> void:
	if what == NOTIFICATION_RESIZED or what == NOTIFICATION_WM_SIZE_CHANGED:
		queue_redraw()
