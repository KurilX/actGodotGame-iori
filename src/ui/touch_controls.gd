extends Control
## Native phones and primary coarse web pointers auto-enable touch controls.
## Desktop stays keyboard-first. ?touch=0/1, --touch and F2 are explicit overrides.
## Gameplay and menus own visibility separately from player preference.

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
var _touch_map := {}          # captured finger -> button id (or "" outside)
var _enabled := false
var _in_game := false
var _modal := false
var _default_stretch: Window.ContentScaleStretch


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

	_default_stretch = get_window().content_scale_stretch
	_enabled = _want_visible()
	_apply_mode()


# ───────────────────── 显示开关 ─────────────────────

func _want_visible() -> bool:
	if "--touch" in OS.get_cmdline_user_args(): return true
	if OS.has_feature("web"):
		var mode := int(JavaScriptBridge.eval("""(() => {
			const q = (new URLSearchParams(location.search).get('touch') || '').toLowerCase();
			if (['1','true','yes'].includes(q)) return 1;
			if (['0','false','no'].includes(q)) return 0;
			return navigator.maxTouchPoints > 0 &&
				matchMedia('(pointer: coarse) and (hover: none)').matches ? 1 : 0;
		})()""",true))
		return mode == 1
	return OS.has_feature("android") or OS.has_feature("ios")


func set_gameplay_active(on: bool) -> void:
	_in_game = on
	if not on: _modal = false
	_sync_visibility()


func set_modal_active(on: bool) -> void:
	_modal = on
	_sync_visibility()


func is_touch_mode() -> bool:
	return _enabled


func _sync_visibility() -> void:
	visible = _enabled and _in_game and not _modal
	if not visible: _release_all()
	queue_redraw()


func _apply_mode() -> void:
	# Phone viewports rarely fit an integral 480x270 multiple. Keep aspect
	# ratio and fill available space without changing desktop pixel scaling.
	var mode := Window.CONTENT_SCALE_STRETCH_FRACTIONAL if _enabled else _default_stretch
	if get_window().content_scale_stretch != mode:
		get_window().content_scale_stretch = mode
	_sync_visibility()


func toggle() -> void:
	_enabled = not _enabled
	_apply_mode()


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
	_add("down","drop_down",Vector2(47,191)/Vector2(480,270),17.0)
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
	if not is_visible_in_tree(): return
	if event is InputEventScreenTouch:
		var e := event as InputEventScreenTouch
		var hit := _hit_test(make_input_local(e).position) if e.pressed and not e.canceled else {}
		if not _touch_map.has(e.index) and hit.is_empty(): return
		if e.pressed and not e.canceled: _track_touch(e.index,hit)
		else:
			_touch_map.erase(e.index)
			_sync_held()
		get_viewport().set_input_as_handled()
	elif event is InputEventScreenDrag:
		var d := event as InputEventScreenDrag
		if not _touch_map.has(d.index): return
		_track_touch(d.index,_hit_test(make_input_local(d).position))
		get_viewport().set_input_as_handled()

func _track_touch(index: int,hit: Dictionary) -> void:
	_touch_map[index] = hit.get("id","")
	_sync_held()

func _sync_held() -> void:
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
	if what in [NOTIFICATION_APPLICATION_FOCUS_OUT,NOTIFICATION_WM_WINDOW_FOCUS_OUT,NOTIFICATION_RESIZED,NOTIFICATION_WM_SIZE_CHANGED]:
		_release_all()
		queue_redraw()
