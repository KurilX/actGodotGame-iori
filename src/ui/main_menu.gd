extends Control

const GameFont := preload("res://src/ui/game_font.gd")
## 主菜单：开始游戏 / 继续游戏 / 设置，外加存档槽导出。
##
## ## 布局
##
##   ┌─────────────────────────────┐
##   │          《缀》              │
##   │        （标题 + 副标题）       │
##   │                             │
##   │   ▸ 开始游戏                 │
##   │   ▸ 继续游戏   <存档摘要>     │
##   │   ▸ 设置                    │
##   │                             │
##   │   存档槽：[导出] [清除]        │
##   └─────────────────────────────┘
##
## ## 键盘与鼠标/touch 双支持
##
## Web 端触屏用户没有键盘，所以按钮必须可点。
## 同时支持上下键 + Enter，方便桌面。

signal start_new_game
signal continue_game
signal open_settings
signal copy_code          # 复制存档码到剪贴板
signal import_code(text: String)   # 从输入框的存档码导入
signal clear_save

const C_BG := Color(0.03, 0.04, 0.09, 1.0)
const C_TITLE := Color("#A8E8C6")
const C_SUB := Color("#5FA882")
const C_TEXT := Color("#E8F0F2")
const C_DIM := Color(0.45, 0.50, 0.62)
const C_ACCENT := Color("#FFC46B")
const C_EDGE := Color("#B9F2FF")

const BTN_W := 150.0
const BTN_H := 25.0
const BTN_GAP := 4.0

const Book := preload("res://src/campaign/book.gd")
const COVER := preload("res://art/thread/title.png")
var _save: Node = null
var confirm := ""
var confirm_time := 0.0
var _selected := 0
var _items: Array[Dictionary] = []
var _t := 0.0
var _hover: int = -1
var _flash := {}          # 按钮 key -> 剩余闪烁


func _ready() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	offset_left = 0
	offset_top = 0
	offset_right = 0
	offset_bottom = 0
	mouse_filter = Control.MOUSE_FILTER_PASS
	set_process(true)
	_build_import_box()
	_rebuild()


# ─────────────── 导入输入框 ───────────────
#
# 用 LineEdit 而不是自绘：存档码要能选中、粘贴、Ctrl+V，
# 自绘输入框要自己实现光标/选区/剪贴板，不值得。

var _import_box: LineEdit
var _import_open := false
var _import_msg := ""
var _import_msg_t := 0.0
var _import_ok := false


func _build_import_box() -> void:
	_import_box = LineEdit.new()
	_import_box.name = "ImportBox"
	_import_box.placeholder_text = "粘贴存档码（AG1.xxxxx）"
	_import_box.visible = false
	_import_box.max_length = 4096
	_import_box.text_submitted.connect(func(_t: String) -> void:
		_submit_import())
	add_child(_import_box)


func _toggle_import_box() -> void:
	_import_open = not _import_open
	_import_box.visible = _import_open
	if _import_open:
		# **必须在这里定位**，不能只在 _draw 里设。
		# _draw 的调用时机不可靠（控件第一次显示时可能还没画），
		# 结果输入框停在 (0,0) 跑到屏幕左上角（实测如此）。
		_layout_import_box()
		_import_box.grab_focus()
		_import_box.text = ""
		_import_msg = ""
	else:
		_import_box.release_focus()
	queue_redraw()


func _layout_import_box() -> void:
	if _import_box == null:
		return
	_import_box.position = Vector2(30,202)
	_import_box.size = Vector2(420,24)


func _submit_import() -> void:
	var txt := _import_box.text.strip_edges()
	if txt.is_empty():
		_set_import_msg("存档码为空", false)
		return
	import_code.emit(txt)


func set_import_result(ok: bool, msg: String) -> void:
	_set_import_msg(msg, ok)
	if ok and _import_open:
		_toggle_import_box()


func _set_import_msg(msg: String, ok: bool) -> void:
	_import_msg = msg
	_import_ok = ok
	_import_msg_t = 3.0
	queue_redraw()


func _input(event: InputEvent) -> void:
	# Esc 关掉导入框（免得焦点困在里面）
	if _import_open and event is InputEventKey and event.pressed \
			and event.keycode == KEY_ESCAPE:
		_toggle_import_box()
		get_viewport().set_input_as_handled()


func bind_save(save: Node) -> void:
	_save = save
	_selected = 1 if _save.has_save() else 0
	_rebuild()


func _rebuild() -> void:
	_items = [
		{"key": "new", "label": "开始游戏", "sub": ""},
		{"key": "continue", "label": "继续游戏", "sub": ""},
		{"key": "settings", "label": "设置", "sub": ""},
	]
	# 继续游戏的副标题显示存档摘要；无存档则置灰
	if _save != null and _save.has_save():
		_items[1]["sub"] = _save.summary()
		_items[1]["enabled"] = true
	else:
		_items[1]["sub"] = "（无存档）"
		_items[1]["enabled"] = false
	# 保证选中项不是禁用的
	if _selected == 1 and not _items[1].get("enabled", true):
		_selected = 0
	queue_redraw()


func refresh() -> void:
	if is_visible_in_tree():
		_selected = 1 if _save.has_save() else 0
		confirm = ""
	_rebuild()


func _notification(what: int) -> void:
	# 窗口尺寸变了要重排输入框，否则它会停在旧位置
	if what == NOTIFICATION_RESIZED and _import_open:
		_layout_import_box()


# ─────────────── 输入 ───────────────

func _process(delta: float) -> void:
	if not visible: return
	_t += delta
	confirm_time = maxf(0,confirm_time-delta)
	if confirm_time<=0: confirm = ""
	for k in _flash.keys():
		_flash[k] -= delta
		if _flash[k] <= 0.0:
			_flash.erase(k)
	if _import_msg_t > 0.0:
		_import_msg_t = maxf(_import_msg_t - delta, 0.0)
		if _import_msg_t <= 0.0:
			_import_msg = ""
	queue_redraw()


func _unhandled_input(event: InputEvent) -> void:
	if not visible or _import_open or get_node("../../SettingsLayer/SettingsPanel").visible:
		return
	if event is InputEventJoypadButton and event.pressed:
		match event.button_index:
			JOY_BUTTON_DPAD_UP: _move(-1)
			JOY_BUTTON_DPAD_DOWN: _move(1)
			JOY_BUTTON_A: _activate(_selected)
		get_viewport().set_input_as_handled()
		return
	if event is InputEventKey and event.pressed and not event.echo:
		match event.keycode:
			KEY_UP, KEY_W:
				_move(-1)
				get_viewport().set_input_as_handled()
			KEY_DOWN, KEY_S:
				_move(1)
				get_viewport().set_input_as_handled()
			KEY_ENTER, KEY_KP_ENTER, KEY_SPACE:
				_activate(_selected)
				get_viewport().set_input_as_handled()
			KEY_E:
				copy_code.emit()
				get_viewport().set_input_as_handled()
			KEY_I:
				_toggle_import_box()
				get_viewport().set_input_as_handled()

	elif event is InputEventMouseMotion:
		_hover = _hit_button(event.position)
		queue_redraw()

	elif event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_LEFT:
			var idx := _hit_button(event.position)
			if idx >= 0:
				_activate(idx)
				get_viewport().set_input_as_handled()
			# 导出/清除按钮
			var hb := _hit_secondary(event.position)
			if hb == "copy":
				copy_code.emit()
				get_viewport().set_input_as_handled()
			elif hb == "import":
				_toggle_import_box()
				get_viewport().set_input_as_handled()
			elif hb == "clear":
				_request_clear()
				get_viewport().set_input_as_handled()

	# 触屏：移动端的 tap 会转成 mouse 事件，上面已经覆盖；
	# 但某些浏览器只发 touch，这里兜底
	elif event is InputEventScreenTouch and event.pressed:
		var idx2 := _hit_button(event.position)
		if idx2 >= 0:
			_activate(idx2)
			get_viewport().set_input_as_handled()


func _move(dir: int) -> void:
	var n := _items.size()
	for i in n:
		_selected = (_selected + dir + n) % n
		if _items[_selected].get("enabled", true):
			break


func _activate(idx: int) -> void:
	if idx < 0 or idx >= _items.size():
		return
	if not _items[idx].get("enabled", true):
		return
	_flash[_items[idx]["key"]] = 0.35
	match _items[idx]["key"]:
		"new":
			if _save.has_save() and confirm!="new":
				confirm = "new"
				confirm_time = 4
				return
			start_new_game.emit()
		"continue":
			continue_game.emit()
		"settings":
			open_settings.emit()


# ─────────────── 布局与命中 ───────────────

func _request_clear() -> void:
	if not _save.has_save(): return
	if confirm=="clear":
		clear_save.emit()
	else:
		confirm = "clear"
		confirm_time = 4

func _btn_rect(i: int, _vs: Vector2) -> Rect2:
	return Rect2(27,109+i*(BTN_H+BTN_GAP),BTN_W,BTN_H)


func _hit_button(pos: Vector2) -> int:
	var vs := get_viewport_rect().size
	for i in _items.size():
		if _btn_rect(i, vs).has_point(pos):
			return i
	return -1


func _secondary_rects(vs: Vector2) -> Dictionary:
	var w := 48.0
	var h := 19.0
	var gap := 3.0
	var x0 := 27.0
	var y := vs.y - 38.0
	return {
		"copy": Rect2(x0, y, w, h),
		"import": Rect2(x0 + w + gap, y, w, h),
		"clear": Rect2(x0 + (w + gap) * 2, y, w, h),
	}


func _hit_secondary(pos: Vector2) -> String:
	var rs := _secondary_rects(get_viewport_rect().size)
	for k in rs:
		if rs[k].has_point(pos):
			return k
	return ""


# ─────────────── 绘制 ───────────────

func _text(t: String,x: float,y: float,w: float,px: int,col: Color) -> void:
	draw_string(GameFont.get_font(),Vector2(x,y),t,HORIZONTAL_ALIGNMENT_CENTER,w,px,col)

func _draw() -> void:
	var vs := get_viewport_rect().size
	draw_texture_rect(COVER,Rect2(Vector2.ZERO,vs),false)
	for i in 62:
		var u := fposmod(i*197.3+sin(i+_t*0.48)*13,480)
		var v := fposmod(i*41.13-_t*(2+i%6),270)
		draw_rect(Rect2(roundf(u),roundf(v),1+i%2,1),Color(1,0.89,0.66,0.42+0.36*sin(i+_t)))
	for i in 54:
		draw_rect(Rect2(i*4,0,4,270),Color(0.025,0.04,0.13,0.82*clampf((54-i)/21.0,0,1)))
	_text("缀",27,67,150,49,Color("#fff3db"))
	for side in [-1,1]:
		var p := Vector2(102+side*35,48)
		draw_line(p,p+Vector2(30*side,0),Color("#bf9469"),1)
		draw_circle(p,2,C_ACCENT)
	_text("十 二 道 天 痕",27,87,150,12,Color("#ffd897"))
	for i in _items.size():
		var rect := _btn_rect(i,vs)
		var selected := i==(_hover if _hover>=0 else _selected)
		var enabled: bool = _items[i].get("enabled",true)
		var col := Color("#ffe0a3") if selected else Color("#cfdef3") if enabled else Color("#687490")
		if selected:
			draw_rect(rect,Color(0.27,0.34,0.54,0.5))
			for j in [rect.position.y,rect.end.y]:
				draw_line(Vector2(rect.position.x,j),Vector2(rect.end.x,j),Color("#927c70"))
			var c := Vector2(47+roundf(sin(_t*4)*2),rect.get_center().y)
			draw_polyline(PackedVector2Array([c+Vector2(-4,0),c+Vector2(0,-4),c+Vector2(4,0),c+Vector2(0,4),c+Vector2(-4,0)]),col,1)
		var label: String = ["开始旅程","继续旅程","设    置"][i]
		_text(label,27,rect.position.y+17,150,13,col)
	if _save and _save.has_save():
		var d: Dictionary = _save.get_data()
		var rec: Dictionary = d.get("thread",{})
		var zone := clampi(int(rec.get("zone",0)),0,11)
		_text("%02d   %s    /    绣片 %d"%[zone+1,Book.zone(zone).name,Book.count(int(rec.get("trials",0)))],25,211,154,10,Color("#abcbdc"))
	else:
		_text("拾起针，沿着红线走。",26,211,152,10,Color("#abcbdc"))
	var rs := _secondary_rects(vs)
	for key in rs:
		var rect: Rect2 = rs[key]
		var col := C_ACCENT if rect.has_point(get_local_mouse_position()) else Color("#adbcd9")
		draw_rect(rect,Color("#132039"))
		_text({"copy":"复制","import":"导入","clear":"清除"}[key],rect.position.x,rect.position.y+13,rect.size.x,10,col)
	if _import_open:
		draw_rect(Rect2(19,174,442,84),C_BG)
		_text("粘贴存档码    /    回车导入    Esc 关闭",20,194,440,11,C_EDGE)
	if _import_msg!="" or confirm!="":
		var line := _import_msg
		if confirm!="": line = "再次选择「%s」会清除当前进度"%("开始旅程" if confirm=="new" else "清除")
		var y := 232 if _import_open else 208
		draw_rect(Rect2(18,y,444,19),C_BG)
		_text(line,18,y+14,444,11,C_ACCENT)
