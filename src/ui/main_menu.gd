extends Control

const Pad := preload("res://src/ui/controller_input.gd")
const GameFont := preload("res://src/ui/game_font.gd")
const Book := preload("res://src/campaign/book.gd")
const Paper := preload("res://src/ui/journal_style.gd")
const COVER := preload("res://art/thread/title_journal_mooncourt.png")
const MAIN := ["开始旅程","继续旅程","设置"]
const SAVE_ACTIONS := ["copy","import","clear"]
const SAVE_LABELS := ["复制","导入","清除"]
const OK := Rect2(283,175,79,28)
const CANCEL := Rect2(371,175,64,28)
const MODAL := Rect2(42,56,396,157)
const FIELD := Rect2(58,128,364,31)

signal start_new_game
signal continue_game
signal open_settings
signal copy_code
signal import_code(text: String)
signal clear_save

var _save: Node
var _selected := 0
var _hover := -1
var _import_box: LineEdit
var _import_open := false
var _import_msg := ""
var _import_msg_t := 0.0
var _import_ok := false
var _confirm := ""
var _cancel_focused := false
var _pad_armed := -1

func _controller_reset() -> void:
	_pad_armed = -1
	_hover = -1
	queue_redraw()

func _ready() -> void:
	add_to_group("controller_ui")
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	mouse_filter = MOUSE_FILTER_PASS
	_import_box = LineEdit.new()
	_import_box.name = "ImportBox"
	_import_box.placeholder_text = "粘贴存档码（AG1.xxxxx）"
	_import_box.max_length = 4096
	_import_box.position = FIELD.position
	_import_box.size = FIELD.size
	_import_box.add_theme_font_override("font",GameFont.get_font())
	_import_box.add_theme_font_size_override("font_size",12)
	_import_box.add_theme_color_override("font_color",Paper.INK)
	_import_box.add_theme_color_override("font_placeholder_color",Paper.MUTED)
	_import_box.add_theme_color_override("caret_color",Paper.INK)
	_import_box.add_theme_color_override("font_selected_color",Paper.CREAM)
	_import_box.add_theme_color_override("selection_color",Paper.RED)
	var field := StyleBoxFlat.new()
	field.bg_color = Paper.SHEET
	field.border_color = Paper.RULING
	field.set_border_width_all(1)
	field.content_margin_left = 8
	field.content_margin_right = 8
	_import_box.add_theme_stylebox_override("normal",field)
	var focus := StyleBoxFlat.new()
	focus.draw_center = false
	focus.border_color = Paper.RED
	focus.set_border_width_all(2)
	_import_box.add_theme_stylebox_override("focus",focus)
	_import_box.hide()
	_import_box.text_submitted.connect(func(_value: String) -> void: _submit_import())
	add_child(_import_box)
	queue_redraw()

func bind_save(save: Node) -> void:
	_save = save
	refresh()

func refresh() -> void:
	if is_visible_in_tree(): _selected = 1 if _has_save() else 0
	_hover = -1
	_confirm = ""
	_pad_armed = -1
	queue_redraw()

func _has_save() -> bool:
	return _save != null and _save.has_save()

func _available(idx: int) -> bool:
	return idx not in [1,3,5] or _has_save()

func _process(delta: float) -> void:
	if not visible or _import_msg_t<=0: return
	_import_msg_t = maxf(_import_msg_t-delta,0)
	if _import_msg_t==0:
		_import_msg = ""
		queue_redraw()

func _move(dir: int) -> void:
	_hover = -1
	for i in 6:
		_selected = posmod(_selected+dir,6)
		if _available(_selected): break

func _activate(idx: int) -> void:
	if idx<0 or idx>5 or not _available(idx): return
	_selected = idx
	match idx:
		0:
			if _has_save(): _open_confirm("new")
			else: start_new_game.emit()
		1: continue_game.emit()
		2: open_settings.emit()
		3: copy_code.emit()
		4: _toggle_import_box()
		5: _open_confirm("clear")

func _open_confirm(what: String) -> void:
	_confirm = what
	_cancel_focused = true
	_hover = -1

func _dismiss() -> void:
	if _import_open: _toggle_import_box()
	_confirm = ""
	_cancel_focused = false
	_hover = -1

func _accept() -> void:
	if _import_open:
		_submit_import()
		return
	var what := _confirm
	_dismiss()
	if what=="new": start_new_game.emit()
	elif what=="clear": clear_save.emit()

func _toggle_import_box() -> void:
	_import_open = not _import_open
	_import_box.visible = _import_open
	if _import_open:
		_import_box.text = ""
		_import_msg = ""
		_cancel_focused = false
		_import_box.grab_focus()
	else:
		_import_box.release_focus()
	queue_redraw()

func _submit_import() -> void:
	var value := _import_box.text.strip_edges()
	if value.is_empty():
		set_import_result(false,"存档码为空")
		return
	import_code.emit(value)

func set_import_result(ok: bool,message: String) -> void:
	_import_msg = message
	_import_ok = ok
	_import_msg_t = 4
	if ok and _import_open: _toggle_import_box()
	queue_redraw()

func _settings_open() -> bool:
	var settings := get_node_or_null("../../SettingsLayer/SettingsPanel") as Control
	return settings != null and settings.visible

func _input(event: InputEvent) -> void:
	if not is_visible_in_tree() or _settings_open(): return
	# The LineEdit processes its own characters and Enter; Esc/joypad are modal.
	var nav := Pad.navigation(event)
	if nav!=KEY_NONE:
		get_viewport().set_input_as_handled()
		if _import_open or not _confirm.is_empty(): _cancel_focused = not _cancel_focused
		else: _move(-1 if nav in [KEY_UP,KEY_LEFT] else 1)
		queue_redraw()
		return
	if event is InputEventJoypadButton and event.button_index in [JOY_BUTTON_A,JOY_BUTTON_B]:
		get_viewport().set_input_as_handled()
		var button: int = event.button_index
		if event.pressed: _pad_armed = button
		elif _pad_armed == button and event.device==Pad.active_device:
			_pad_armed = -1
			if button==JOY_BUTTON_B: _dismiss()
			elif _import_open or not _confirm.is_empty():
				if _cancel_focused: _dismiss()
				else: _accept()
			else: _activate(_selected)
		queue_redraw()
		return
	if _import_open and event is InputEventKey and event.pressed and event.keycode==KEY_ESCAPE:
		_dismiss()
		get_viewport().set_input_as_handled()

func _unhandled_input(event: InputEvent) -> void:
	if not is_visible_in_tree() or _settings_open(): return
	if event is InputEventKey and event.pressed and not event.echo and not _import_open:
		match event.keycode:
			KEY_UP, KEY_W, KEY_LEFT, KEY_DOWN, KEY_S, KEY_RIGHT:
				if not _confirm.is_empty(): _cancel_focused = not _cancel_focused
				else: _move(-1 if event.keycode in [KEY_UP,KEY_W,KEY_LEFT] else 1)
			KEY_ENTER, KEY_KP_ENTER, KEY_SPACE:
				if not _confirm.is_empty():
					if _cancel_focused: _dismiss()
					else: _accept()
				else: _activate(_selected)
			KEY_ESCAPE: _dismiss()
			KEY_E:
				if _confirm.is_empty(): _activate(3)
			KEY_I:
				if _confirm.is_empty(): _activate(4)
			_: return
		get_viewport().set_input_as_handled()
	elif event is InputEventMouseMotion:
		_hover = _hit(make_input_local(event).position)
	elif event is InputEventMouseButton and event.pressed and event.button_index==MOUSE_BUTTON_LEFT:
		# Touch-only browsers send a real touch; suppress its emulated duplicate.
		if event.device==InputEvent.DEVICE_ID_EMULATION: return
		_point(make_input_local(event).position)
	elif event is InputEventScreenTouch and event.pressed and not event.canceled:
		_point(make_input_local(event).position)
	else: return
	queue_redraw()

func _point(at: Vector2) -> void:
	if _import_open or not _confirm.is_empty():
		if OK.has_point(at): _accept()
		elif CANCEL.has_point(at): _dismiss()
		else: return
	else:
		var idx := _hit(at)
		if idx<0: return
		_activate(idx)
	get_viewport().set_input_as_handled()

func _btn_rect(i: int,_vs: Vector2 = Vector2.ZERO) -> Rect2:
	return Rect2(27,116+i*28,137,26)

func _save_rect(i: int) -> Rect2:
	return Rect2(77+i*35,238,32,25)

func _hit(at: Vector2) -> int:
	for i in 3:
		if _btn_rect(i).has_point(at): return i
		if _save_rect(i).has_point(at): return i+3
	return -1

func _touch_ui() -> bool:
	var controls := get_node_or_null("../../TouchLayer/TouchControls")
	return Pad.touch or (is_instance_valid(controls) and controls.is_touch_mode())


func _draw() -> void:
	var font := GameFont.get_font()
	var size := get_viewport_rect().size
	Paper.page(self,size)
	Paper.label(self,font,"针路  /  织的手记",Vector2(26,18),11,Paper.MUTED)
	Paper.label(self,font,"卷一",Vector2(410,18),10,Paper.MUTED)
	draw_line(Vector2(24,24),Vector2(429,24),Paper.RULING,1)
	Paper.label(self,font,"缀",Vector2(27,82),52)
	draw_rect(Rect2(90,38,15,23),Paper.RED,false,1)
	Paper.center(self,font,"针",Rect2(90,38,15,22),10,Paper.RED)
	Paper.label(self,font,"十二道天痕",Vector2(30,99),14,Paper.MUTED)
	var plate := Rect2(209,43,243,153)
	Paper.card(self,plate)
	Paper.paint_cover(self,COVER,Rect2(214,48,233,131),Vector2(0.72,0.50))
	Paper.tape(self,313,39)
	Paper.label(self,font,"图 01   月瓷庭",Vector2(217,190),10,Paper.MUTED)
	Paper.label(self,font,"01 / 12",Vector2(403,190),10,Paper.MUTED)
	for i in 3:
		var box := _btn_rect(i)
		var active := i==(_hover if _hover>=0 and _available(_hover) else _selected) and _available(i)
		if active:
			draw_rect(box,Paper.RED)
			Paper.diamond(self,Vector2(box.end.x-8,box.get_center().y),2,Paper.CREAM)
		else: draw_line(Vector2(box.position.x,box.end.y),box.end,Paper.RULING,1)
		var col := Paper.CREAM if active else Paper.INK if _available(i) else Color("#776b58")
		Paper.label(self,font,"0%d"%(i+1),box.position+Vector2(6,17),9,col)
		Paper.label(self,font,MAIN[i],box.position+Vector2(27,18),13,col)
		if not _available(i): Paper.label(self,font,"无存档",box.position+Vector2(91,17),9,col)
	var old := "拾起针，沿着红线走。"
	var progress := ""
	if _has_save():
		var rec: Dictionary = _save.get_data().get("thread",{})
		var zone := clampi(int(rec.get("zone",0)),0,11)
		old = "上回停在   "+str(Book.zone(zone).name)
		progress = "绣片 %02d / 12"%Book.count(int(rec.get("trials",0)))
	Paper.label(self,font,old,Vector2(210,217),12)
	Paper.label(self,font,progress,Vector2(376,217),10,Paper.MUTED)
	draw_line(Vector2(25,232),Vector2(453,232),Paper.RULING,1)
	Paper.label(self,font,"存档管理",Vector2(26,254),10,Paper.MUTED)
	for i in 3:
		var idx := i+3
		Paper.action(self,font,_save_rect(i),SAVE_LABELS[i],idx==_selected or idx==_hover,_available(idx))
	Paper.label(self,font,("%s 选择  %s 确认"%["摇杆",Pad.glyph(0)] if Pad.pad else "轻点选择" if _touch_ui() else "↑ ↓ 选择   Enter 确认"),Vector2(310,254),10,Paper.MUTED)
	if _import_open or not _confirm.is_empty():
		draw_rect(Rect2(Vector2.ZERO,size),Color("#25191b",0.58))
		Paper.card(self,MODAL)
		draw_rect(Rect2(MODAL.position,Vector2(MODAL.size.x,3)),Paper.RED)
		var title := "导入存档" if _import_open else "开始新旅程？" if _confirm=="new" else "清除当前存档？"
		Paper.label(self,font,title,Vector2(58,85),17)
		var hint := "粘贴存档码，回车导入。原有进度会被替换。" if _import_open else "继续操作会清除当前进度。"
		Paper.label(self,font,hint,Vector2(58,111),12,Paper.MUTED)
		var ok := "导入" if _import_open else "确认"
		Paper.action(self,font,OK,ok,not _cancel_focused)
		Paper.action(self,font,CANCEL,"取消",_cancel_focused)
		Paper.label(self,font,("%s 确认  %s 返回"%[Pad.glyph(0),Pad.glyph(1)] if Pad.pad else "轻点按钮" if _touch_ui() else "Enter / Esc"),Vector2(58,192),10,Paper.MUTED)
		if not _import_msg.is_empty():
			Paper.label(self,font,_import_msg,Vector2(58,168),10,Paper.RED)
	elif not _import_msg.is_empty():
		draw_rect(Rect2(204,199,249,26),Paper.SHEET)
		Paper.label(self,font,_import_msg,Vector2(210,216),11,Paper.INK if _import_ok else Paper.RED)
