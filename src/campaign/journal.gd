extends Control
## Overlay and controller for the route map, story cards and quick retry.
const Pad := preload("res://src/ui/controller_input.gd")
const Village := preload("res://src/campaign/village.gd")
const VISIT := Rect2(343,57,130,22)
var village := Village.new()
const RelicUI := preload("res://src/ui/relic_panel.gd")
var relic_note := ""
var shop_verdict := ""
const Shop := preload("res://src/ui/village_shop.gd")
var shop_id := ""
var shop_mood := 0
var shop_kind := ""
var shop_line := ""
var shop_lines: Array[String] = []
var shop_chars := 0
var shop_tick := 0.0
const Book := preload("res://src/campaign/book.gd")
const Cinematic := preload("res://src/campaign/cutscene.gd")
const Notebook := preload("res://src/ui/journal_style.gd")
const Copper := preload("res://src/ui/copper_ui.gd")
const NEXT := Rect2(280,237,97,28)
const SKIP := Rect2(383,237,81,28)
var reel := Cinematic.new()
var playing := false
var pad_armed := -1
const FontKit := preload("res://src/ui/game_font.gd")
const INK := Copper.VOID
const PAPER := Copper.CREAM
const GOLD := Copper.GOLD
const FADE := Copper.DIM
const MINT := Copper.OPEN
const RED := Copper.LOCKED
const MAP := Rect2(393,6,80,21)
const PAUSE := Rect2(393,31,80,21)
var game: Node
var stage: Node
var page := ""
var cursor := 0
var region := 0
var fade := 0.0
var msg := ""
var msg_t := 0.0
var lock := 0.0
var clock := 0.0
var failure := ""
var font: Font
const Forms := preload("res://src/player/needle_routes.gd")
const FORM_PAGES := 11
var form_page := 0
var hint := ""
var hint_t := 0.0
var keys := []
var _atlas_edges: Dictionary = {}

func _controller_reset() -> void:
	pad_armed = -1
	village.held.clear()
	village.armed = ""
	queue_redraw()

func _ready() -> void:
	add_to_group("controller_ui")
	process_mode = Node.PROCESS_MODE_ALWAYS
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	font = FontKit.get_font()
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	add_child(village)
	village.departed.connect(close)
	village.shop_requested.connect(func():
		if page!="village" or village.mode!="walk": return
		village.held.clear()
		village.armed = ""
		village.hide()
		relic_note = ""
		shop_verdict = ""
		open("relic_shop"))
	village.crossed.connect(func(z: int,r: int):
		close()
		game._go(z,r,3))
	village.recorded.connect(func(mask: int):
		game.village_notes = mask
		game._write_save())

func attach(room: Node,start: bool) -> void:
	stage = room
	page = ""
	region = stage.zone
	playing = false
	fade = 0.36
	msg_t = 0
	stage.message.connect(say)
	hint = ["收集两枚丝结  ·  金色高台停留进入试炼","击败金印守卫   ·   高处双灯可代破一印","左门可随时离开  ·  失败可重试","蓝弹可挥刀弹反  ·  红弹需闪避"][stage.room]
	hint_t = 4.2
	if game.at_moon_gate() or (stage.zone==0 and stage.room==0):hint += "　·　西门旁可入血月回廊"
	if start: open("story")

func say(label: String,seconds: float) -> void:
	msg = label
	msg_t = seconds

func open(mode: String) -> void:
	if not is_instance_valid(stage): return
	if page=="":
		game._touch.set_modal_active(true)
		game._combo.set_modal_covered(true)
		game._panel.set_process_unhandled_input(false)
	page = mode
	if mode=="relic_shop": Shop.prepare(self)
	if mode=="manual": form_page=0
	pad_armed = -1
	keys.clear()
	playing = mode in ["story","duel_intro","victory","memory","ending"]
	game.audio.set_story_playback(playing)
	if playing:
		reel.start(mode,stage.zone,game.trials==4095)
		fade = 0.0
	game.get_tree().paused = true
	lock = 0.15
	cursor = 0
	region = stage.zone
	_sync_choices()
	queue_redraw()

func visit(zone: int,physical := false) -> void:
	if stage.pending or game.switching or not Village.available(zone,game.wins): return
	open("village")
	game.audio.set_story_playback(true)
	var sprite: AnimatedSprite2D = stage.player.get_node("Visual/AnimatedSprite2D")
	var side := -1
	if physical: side = 0 if stage.room==int(Village.by_zone(zone).room) else 1
	var unlocked: bool = side==1 or bool((game.knot_paths|game.trials|game.wins) & (1<<zone))
	village.light_grade=game.chapter_light_grade
	village.enter(zone,game.village_notes,sprite.sprite_frames,side,unlocked)

func close() -> void:
	if is_instance_valid(stage): stage.player.suppress_modal_inputs()
	pad_armed = -1
	village.hide()
	if page!="":
		game._touch.set_modal_active(false)
		game._combo.set_modal_covered(false)
		game._panel.set_process_unhandled_input(true)
	page = ""
	playing = false
	keys.clear()
	get_tree().paused = false
	game.audio.set_story_playback(false)
	queue_redraw()

func _process(delta: float) -> void:
	if not is_visible_in_tree(): return
	clock += delta
	lock = maxf(0,lock-delta)
	fade = maxf(0,fade-delta)
	if playing and reel.tick(delta): _finish_reel()
	if page=="relic_shop": Shop.tick(self,delta)
	if page=="":
		msg_t = maxf(0,msg_t-delta)
		hint_t = maxf(0,hint_t-delta)
	queue_redraw()

func _input(e: InputEvent) -> void:
	if not is_visible_in_tree() or not is_instance_valid(stage): return
	if game._panel.visible: return
	if page=="village":
		get_viewport().set_input_as_handled()
		village.handle(e)
		return
	var finger: bool = e is InputEventScreenTouch and e.pressed and not e.canceled
	var mouse: bool = e is InputEventMouseButton and e.button_index==MOUSE_BUTTON_LEFT and e.pressed
	if mouse and e.device==InputEvent.DEVICE_ID_EMULATION:
		if playing or page!="": get_viewport().set_input_as_handled()
		return
	var click: bool = mouse or finger
	var local_pos := Vector2.ZERO
	if click: local_pos = make_input_local(e).position
	if playing and e is InputEventJoypadButton:
		# A/B also map to jump/dash. Hand back control on release, never on press.
		get_viewport().set_input_as_handled()
		if lock>0 or not e.button_index in [JOY_BUTTON_A,JOY_BUTTON_B,JOY_BUTTON_START]: return
		if e.pressed: pad_armed = e.button_index
		elif pad_armed==e.button_index and e.device==Pad.active_device:
			pad_armed = -1
			if e.button_index==JOY_BUTTON_A: _next_shot()
			else: _finish_reel()
		return
	var k := KEY_NONE
	if e is InputEventKey and e.pressed and not e.echo:
		k = e.keycode
	elif e is InputEventJoypadButton or e is InputEventJoypadMotion:
		k = Pad.navigation(e)
		if page=="" and e is InputEventJoypadMotion: return # Looking/moving up must not enter a village.
		if e is InputEventJoypadButton:
			var btn: int = e.button_index
			if page=="":
				if e.pressed:
					match btn:
						JOY_BUTTON_START: k = KEY_ESCAPE
						JOY_BUTTON_BACK:
							open("field")
							get_viewport().set_input_as_handled()
							return
						JOY_BUTTON_LEFT_SHOULDER: k = KEY_F1
						JOY_BUTTON_RIGHT_SHOULDER: k = KEY_E
				# East face is dash in the field; never interpret it as back here.
			elif btn in [JOY_BUTTON_A,JOY_BUTTON_B,JOY_BUTTON_START,JOY_BUTTON_BACK,JOY_BUTTON_LEFT_SHOULDER]:
				get_viewport().set_input_as_handled()
				if e.pressed:
					pad_armed = btn if lock<=0 else -1
					return
				if pad_armed!=btn or e.device!=Pad.active_device: return
				pad_armed = -1
				k = KEY_ENTER if btn==JOY_BUTTON_A else KEY_ESCAPE
				if btn==JOY_BUTTON_START and page not in ["failed","ending"]:
					if stage.pending: open("failed")
					else: close()
					return
	if playing:
		# Consume both press and release before another overlay or the player can act.
		get_viewport().set_input_as_handled()
		if lock>0: return
		if click:
			if SKIP.has_point(local_pos): _finish_reel()
			elif NEXT.has_point(local_pos): _next_shot()
		elif k==KEY_ESCAPE: _finish_reel()
		elif k in [KEY_ENTER,KEY_RIGHT]: _next_shot()
		return
	if page=="":
		var touch: bool = game._touch.is_touch_mode()
		if not stage.pending and (k==KEY_Q or (click and RelicUI.wheel_hit(touch,local_pos))):
			relic_note = ""
			open("relics")
			get_viewport().set_input_as_handled()
		elif not stage.pending and (k==KEY_E or (click and RelicUI.OPEN_BOX.has_point(local_pos))) and game.try_relic_chest():
			get_viewport().set_input_as_handled()
		elif game.at_moon_gate() and ((click and VISIT.has_point(local_pos)) or k in [KEY_E,KEY_UP]):
			if game.enter_moon():get_viewport().set_input_as_handled()
		elif Village.at_sign(stage) and ((click and VISIT.has_point(local_pos)) or k in [KEY_E,KEY_UP]):
			visit(stage.zone,true)
			get_viewport().set_input_as_handled()
		elif k in [KEY_F1,KEY_TAB]:
			open("manual")
			get_viewport().set_input_as_handled()
		elif k==KEY_ESCAPE or (click and PAUSE.has_point(local_pos)):
			open("pause")
			get_viewport().set_input_as_handled()
		elif k==KEY_M or (click and MAP.has_point(local_pos)):
			open("route")
			get_viewport().set_input_as_handled()
		return
	get_viewport().set_input_as_handled()
	if not click and k==KEY_NONE: return
	if lock>0: return
	if click:
		if page=="relic_shop" and Shop.SPEECH.has_point(local_pos):
			_select("shop_skip")
			return
		if page=="route":
			for i in 12:
				if _tab(i).has_point(local_pos):
					_select("region"+str(i))
					return
		for i in keys.size():
			var item: Array = keys[i]
			if item[0].has_point(local_pos):
				if page in ["relics","relic_shop"]: cursor = i
				_select(item[1])
				return
		return
	if k in [KEY_ESCAPE,KEY_M,KEY_TAB,KEY_F1]:
		if page=="relic_shop":
			_select("relic_back")
			return
		if page in ["route","world","field","pause","manual"] and stage.pending: open("failed")
		elif page=="failed": _select("again")
		elif page=="ending": _select("menu")
		elif page in ["field","world"] or (page=="manual" and not k in [KEY_F1,KEY_TAB]): open("route")
		else: close()
		return
	if page=="manual" and k in [KEY_LEFT,KEY_A,KEY_RIGHT,KEY_D]:
		_select("form_previous" if k in [KEY_LEFT,KEY_A] else "form_next")
		return
	if page=="route" and k in [KEY_LEFT,KEY_A,KEY_RIGHT,KEY_D]:
		region = posmod(region+(-1 if k in [KEY_LEFT,KEY_A] else 1),12)
		cursor = 1
		_sync_choices()
		return
	if keys.is_empty(): return
	if page=="world" and k in [KEY_LEFT,KEY_A,KEY_RIGHT,KEY_D]:
		cursor = posmod(cursor+(-1 if k in [KEY_LEFT,KEY_A] else 1),keys.size())
		return
	if page=="relic_shop" and k in [KEY_RIGHT,KEY_D,KEY_LEFT,KEY_A]:
		var target := "shop_buy" if k in [KEY_RIGHT,KEY_D] else "shop_pick:"+shop_id
		for i in keys.size():
			if keys[i][1]==target: cursor=i; break
		return
	if k in [KEY_UP,KEY_W]: cursor = posmod(cursor-1,keys.size())
	if k in [KEY_DOWN,KEY_S]: cursor = posmod(cursor+1,keys.size())
	if page=="relic_shop" and k in [KEY_DOWN,KEY_S,KEY_UP,KEY_W]:
		var choice: String = keys[cursor][1]
		if choice.begins_with("shop_pick:"): _select(choice)
	if k in [KEY_ENTER,KEY_SPACE,KEY_J]: _select(keys[clampi(cursor,0,keys.size()-1)][1])

func _next_shot() -> void:
	if reel.advance(): _finish_reel()
	else: lock = 0.16
	queue_redraw()

func _finish_reel() -> void:
	if not playing: return
	playing = false
	if page=="ending":
		game.audio.set_story_playback(false)
		# The cinematic must hand control to an actual choice, not the final portal.
		keys.clear()
		cursor = 0
		lock = 0.18
		_sync_choices()
	else:
		var victory:bool = page=="victory" and not stage.replay and not stage.cleared
		close()
		if victory:
			var n:=0
			for row in Forms.all():
				if row.lane!="relic" and int(row.gate)==Forms.tally(game.wins): n+=1
			if n>0: say("新学会 %d 个招式 · 操作手册查看针谱"%n,4.0)
	queue_redraw()

func _select(action: String) -> void:
	if page=="relic_shop":
		if action.begins_with("shop_pick:"):
			var id := action.get_slice(":",1)
			if Shop.Items.STORES.get(village.area,{}).has(id): shop_id=id
			queue_redraw()
			return
		if action=="shop_ask":
			Shop.ask(self)
			return
		if action=="shop_skip":
			shop_chars = shop_line.length()
			queue_redraw()
			return
		if action=="shop_buy": action = "buy:"+shop_id
	if action.begins_with("wear:") or action.begins_with("buy:"):
		var id := action.get_slice(":",1)
		var verdict: String
		var paired_before := false
		if page=="relics" and action.begins_with("wear:"):
			verdict = game.relics.toggle(id)
		elif page=="relic_shop" and action.begins_with("buy:"):
			paired_before = Shop.pair_owned(self)
			verdict = game.relics.buy(village.area,id,game.wins)
		else: return
		if page=="relic_shop":
			shop_verdict = verdict
			Shop.result(self,id,verdict,paired_before)
		relic_note = RelicUI.RESULT.get(verdict,"")
		if verdict in ["equipped","removed","bought"]:
			game.sync_relics()
			game._write_save()
		_sync_choices()
		queue_redraw()
		return
	if action=="relic_back":
		if page=="relic_shop":
			open("village")
			village.lock = 0.16
			village.show()
			game.audio.set_story_playback(true)
		else: close()
		return
	if action=="resume" and stage.pending: action = "again"
	if action.begins_with("chapter"):
		open("route")
		region = int(action.substr(7))
		_sync_choices()
		return
	if action.begins_with("region"):
		region = int(action.substr(6))
		cursor = 1
		_sync_choices()
		return
	match action:
		"form_previous","form_next":
			form_page=posmod(form_page+(-1 if action=="form_previous" else 1),FORM_PAGES)
			_sync_choices()
			queue_redraw()
		"visit":
			if page=="route": visit(region)
		"field": open("field")
		"relics":
			relic_note = ""
			open("relics")
		"manual": open("manual")
		"route": open("route")
		"world": open("world")
		"resume": close()
		"menu":
			close()
			game._return_to_menu()
		"again","home","duel","exit","trial":
			if action in ["home","trial"] and region>0 and not (game.wins & (1<<(region-1))): return
			if action=="duel" and not (game.wins & (1<<region)): return
			var where := int(stage.room)
			var z := int(stage.zone)
			if action=="home": where = 0
			if action=="duel": where = 3
			if action=="trial": where = 2
			if action=="exit": where = 0
			if action in ["home","duel","trial"]: z = region
			close()
			game._go(z,where,2 if action=="exit" else stage.entry if action=="again" else 0,action=="duel" or (action=="again" and stage.replay))
		"shake":
			game.shake_on = not game.shake_on
			stage.eye.allow_shake = game.shake_on
		"light":
			game.chapter_light_grade = (game.chapter_light_grade+1)%3
			stage.lighting.set_grade(game.chapter_light_grade)
		"sound":
			var id := AudioServer.get_bus_index("BGM")
			AudioServer.set_bus_mute(id,not AudioServer.is_bus_mute(id))

	if action in ["light","sound","shake"]: _sync_choices()

func _label(s: String,x: float,y: float,size_px := 11,c := PAPER,w := -1.0) -> void:
	draw_string(font,Vector2(x,y),s,HORIZONTAL_ALIGNMENT_CENTER if w>0 else HORIZONTAL_ALIGNMENT_LEFT,w,size_px,c)

var _rows := []

func _tab(i: int) -> Rect2:
	return Rect2(30+i*35,44,32,21)

func _row(rect: Rect2,label: String,action: String,enabled := true) -> void:
	_rows.append([rect,label,action,enabled])
	if enabled: keys.append([rect,action])

func _sync_choices() -> void:
	keys.clear()
	_rows.clear()
	if playing: return
	match page:
		"relics": RelicUI.rows(self)
		"relic_shop": Shop.choices(self)
		"route":
			var unlocked: bool = region==0 or bool(game.wins & (1<<(region-1)))
			var done: bool = bool(game.wins & (1<<region))
			_row(Rect2(28,227,66,23),"继续","resume")
			_row(Rect2(98,227,66,23),"回访","home",unlocked)
			_row(Rect2(168,227,66,23),"试炼","trial",unlocked)
			_row(Rect2(238,227,66,23),"再战","duel",done)
			_row(Rect2(308,227,66,23),"招式","manual")
			_row(Rect2(378,227,72,23),"主菜单","menu")
			_row(Rect2(370,117,81,23),"全境地图","world")
			if not Village.by_zone(region).is_empty():
				_row(Rect2(29,181,126,23),"访村  ·  "+str(Village.by_zone(region).name),"visit",unlocked and not stage.pending)
			_row(Rect2(253,191,63,23),"光影 "+["关","柔和","HD-2D"][game.chapter_light_grade],"light")
			_row(Rect2(320,191,63,23),"震屏  "+("开" if game.shake_on else "关"),"shake")
			_row(Rect2(387,191,64,23),"配乐  "+("关" if AudioServer.is_bus_mute(AudioServer.get_bus_index("BGM")) else "开"),"sound")
			_row(Rect2(158,181,92,23),"本室地图","field")
		"field":
			_row(Rect2(303,195,154,23),"章节地图","route")
			_row(Rect2(303,224,154,24),"继续游戏","resume")
		"manual":
			_row(Rect2(39,220,101,24),"上一页","form_previous")
			_row(Rect2(183,220,114,24),"返回地图","route")
			_row(Rect2(340,220,101,24),"下一页","form_next")
		"failed":
			_row(Rect2(92,166,93,26),"重试","again")
			_row(Rect2(192,166,95,26),"地图","route")
			_row(Rect2(294,166,94,26),"离开试炼" if stage.room==2 else "主菜单","exit" if stage.room==2 else "menu")
		"ending":
			_row(Rect2(128,166,105,26),"回访地图","route")
			_row(Rect2(247,166,105,26),"主菜单","menu")
		"pause":
			_row(Rect2(137,80,206,24),"继续游戏","resume")
			_row(Rect2(137,111,206,24),"房间地图","field")
			_row(Rect2(137,142,100,24),"操作手册","manual")
			_row(Rect2(243,142,100,24),"四槽誓环","relics",not stage.pending)
			_row(Rect2(137,173,206,24),"章节地图 / 设置","route")
			_row(Rect2(137,204,206,24),"返回主菜单","menu")

		"world":
			for i in 12: _row(_world_box(i),"%02d %s"%[i+1,Book.zone(i).name],"chapter"+str(i))
			_row(Rect2(302,225,151,24),"返回章节地图","route")
	cursor = clampi(cursor,0,maxi(0,keys.size()-1))

func _button(rect: Rect2,s: String,action: String,enabled := true) -> void:
	var focused: bool = not keys.is_empty() and keys[clampi(cursor,0,keys.size()-1)][1]==action
	var on := enabled and (focused or (not Pad.pad and rect.has_point(get_local_mouse_position())))
	Copper.button(self,font,rect,s,on,enabled)

func _draw() -> void:
	if not is_instance_valid(stage): return
	if page=="village": return
	if playing:
		_draw_reel()
		return
	if page=="":
		_hud()
		if game.at_moon_gate():Copper.button(self,font,VISIT,"进入血月回廊 E / RB",true,true,10)
	else:
		draw_rect(Rect2(0,0,480,270),Color(INK,0.76))
		match page:
			"relics": RelicUI.draw_sheet(self)
			"relic_shop": Shop.draw(self)
			"field": _field()
			"route": _route()
			"world": _world_map()
			"manual": _manual()
			"pause": _pause_panel()
			_: _card()
		if page!="relic_shop":
			for row in _rows: _button(row[0],row[1],row[2],row[3])
		if Pad.pad and page!="relic_shop":
			var nav := "↑↓ 选择   ←→ 章节" if page=="route" else "↑↓ 选择"
			_label("%s   %s 确认   %s 返回"%[nav,Pad.glyph(0),Pad.glyph(1)],20,258,9,FADE,440)
	if fade>0: draw_rect(Rect2(0,0,480,270),Color(INK,fade/0.36))

func drop_controls() -> String:
	if Pad.pad: return "按住向下 + "+Pad.glyph(0)
	if is_instance_valid(game._touch) and game._touch.visible: return "按住左侧下键 + 点跳"
	return "按住 S 或 ↓ + 空格"

func _hud() -> void:
	RelicUI.draw_hud(self)
	var p: Node = stage.player
	var z: Dictionary = stage.region
	var b: Node = stage.boss if is_instance_valid(stage.boss) else null
	var battling: bool = b!=null and not stage.boss_won
	Copper.life(self,font,p.get_hearts(),p.max_life,clampf(1.0-p._dash_cd/(p.DASH_DURATION+p.DASH_COOLDOWN),0,1))
	Copper.button(self,font,MAP,("本室 "+Pad.glyph(7) if Pad.pad else "地图" if game._touch.is_touch_mode() else "地图 M"),false,true,10)
	Copper.button(self,font,PAUSE,"暂停 "+(Pad.glyph(6) if Pad.pad else "" if game._touch.is_touch_mode() else "Esc"),false,true,10)
	if battling:
		var action: String = "秘技" if b.move=="绝" else b.LABEL.get(b.move,"攻击")
		var alert := ""
		match b.beat:
			b.Beat.TELL: alert = action+" · 前摇"
			b.Beat.STRIKE: alert = action+" · 出招"
			b.Beat.LINK: alert = "连段 · 追击预警"
			b.Beat.STUN: alert = "破势 · 可反击"
			b.Beat.REST: alert = "收招 · 可反击"
		if b.shift: alert = "换阶段"
		Copper.boss(self,font,z.boss,clampf(b.hp/float(b.max_hp),0,1),b.phase,alert,b.beat in [b.Beat.TELL,b.Beat.STRIKE,b.Beat.LINK])
	else:
		Copper.plate(self,Rect2(135,6,247,40))
		_label("%02d  %s · %s"%[stage.zone+1,z.name,z.rooms[stage.room]],143,21,11,GOLD)
		_label(stage.goal,143,36,10,PAPER)
	var visiting: bool = Village.at_sign(stage)
	if msg_t>0:
		var center := 173.0 if visiting else 240.0
		var w := minf(318.0,font.get_string_size(msg,HORIZONTAL_ALIGNMENT_LEFT,-1,10).x+18)
		Copper.plate(self,Rect2(center-w/2,54,w,18))
		_label(msg,center-w/2+4,67,10,PAPER,w-8)
	if stage.zone==0 and stage.room==0 and time_hint():
		var x: float = p.position.x
		hint = "A / D 移动   空格跳跃   J 轻击   L 重击   K 闪避" if x<201 else "高台停留进入试炼   ·   沿地面向右走主线" if x<390 else "轻轻重 挑空    重轻 引线    M 查看招式"
		if Pad.pad: hint = ("摇杆移动  %s 跳  %s 轻击  %s 重击  %s 闪避"%[Pad.glyph(0),Pad.glyph(2),Pad.glyph(3),Pad.glyph(1)]) if x<201 else hint.replace("M 查看招式",Pad.glyph(4)+" 查看招式")
		elif game._touch.visible: hint = "左侧移动     右侧跳跃、闪避和轻重攻击" if x<201 else "跳到金色高台停留进入试炼"
	var on_grate: bool = p.is_on_floor() and p.drop_support.ready
	if on_grate or hint_t>0 or time_hint():
		var w := 286.0 if game._touch.visible else 332.0
		var y := 243.0
		Copper.plate(self,Rect2(240-w/2,y,w,18))
		var text := "下穿一层   ·   "+drop_controls() if on_grate else hint
		_label(text,240-w/2,y+13,10,MINT if on_grate else PAPER,w)
	if visiting:
		Copper.button(self,font,VISIT,("访村 "+Pad.glyph(5)+" / ↑" if Pad.pad else "访村" if game._touch.is_touch_mode() else "访村  E / 上"),true)

func _pause_panel() -> void:
	Copper.plate(self,Rect2(119,29,242,211),Copper.PANEL)
	_label("暂停 / 游戏已暂停",119,54,15,GOLD,242)
	_label("%s · 继续后返回当前位置"%str(stage.region.rooms[stage.room]),119,69,10,FADE,242)

func _draw_reel() -> void:
	draw_rect(Rect2(0,0,480,270),INK)
	Copper.plate(self,Rect2(8,6,464,258),Copper.PANEL)
	var title := "记忆绣片" if page=="memory" else "针路"
	_label("%02d   %s / %s"%[stage.zone+1,stage.region.name,title],21,20,11,GOLD)
	_label("织的手记",383,20,10,FADE,76)
	draw_line(Vector2(21,25),Vector2(457,25),Copper.EDGE)
	Copper.plate(self,Rect2(20,35,270,189))
	reel.paint(self,Rect2(25,40,260,165))
	_label("%s / %s"%[stage.region.name,stage.region.rooms[stage.room]],29,217,10,FADE)
	Copper.plate(self,Rect2(252,53,209,177),Copper.COAL)
	Notebook.portrait(self,Rect2(264,65,29,29))
	var author := "织的记忆" if page=="memory" else "织的手记"
	_label(author,302,78,13,GOLD)
	_label(reel.heading(),302,94,10,PAPER)
	draw_line(Vector2(264,103),Vector2(448,103),Copper.EDGE)
	Notebook.lines(self,font,reel.caption(),Vector2(265,128),181,14,20,PAPER)
	var total: int = reel.shots.size()
	_label("%02d / %02d"%[reel.index+1,total],265,214,10,FADE)
	for i in total:
		draw_rect(Rect2(327+15*i,210,10,2),GOLD if i<=reel.index else Copper.GRID)
	var over_skip := not Pad.pad and SKIP.has_point(get_local_mouse_position())
	Copper.button(self,font,NEXT,("下一幕 " if reel.index+1<total else "继续 ")+(Pad.glyph(0) if Pad.pad else "" if game._touch.is_touch_mode() else "Enter"),not over_skip and pad_armed!=JOY_BUTTON_B, true,10)
	Copper.button(self,font,SKIP,"跳过 "+(Pad.glyph(1) if Pad.pad else "" if game._touch.is_touch_mode() else "Esc"),over_skip or pad_armed==JOY_BUTTON_B,true,10)

func time_hint() -> bool:
	return stage.zone==0 and stage.room==0 and stage.time<31

func _route() -> void:
	var z := Book.zone(region)
	var unlocked: bool = region==0 or bool(game.wins & (1<<(region-1)))
	var done := bool(game.wins & (1<<region))
	Copper.plate(self,Rect2(13,8,454,254),Copper.PANEL)
	_label("针 路    /    %02d  %s"%[region+1,z.name],30,33,15,GOLD)
	_label("首领  %d / 12     绣片  %d / 12"%[Book.count(game.wins),Book.count(game.trials)],293,32,10,MINT)
	for i in 12:
		var rect := _tab(i)
		var available := i==0 or bool(game.wins&(1<<(i-1)))
		var c := GOLD if region==i else MINT if game.wins&(1<<i) else PAPER if available else FADE
		Copper.plate(self,rect,Copper.ACTIVE if region==i else Copper.COAL,c,3)
		_label(("%02d" if available else "%02d×")%(i+1),rect.position.x,59,10,c,32)
		if game.trials&(1<<i): draw_rect(Rect2(rect.position.x+4,62,24,2),GOLD)
	# The panel and the doors read the same room graph.
	var nodes := [Vector2(73,110),Vector2(199,84),Vector2(199,133),Vector2(326,110)]
	var seams: Array[String] = []
	for i in 4:
		for door in Book.field(region,i).doors:
			var to := int(door.to)
			if to>=48: continue
			var target := int(to/4)
			if target==region:
				if i<to%4: draw_line(nodes[i],nodes[to%4],MINT if unlocked else FADE,1)
			elif door.gate=="region":
				var chapter := "%02d"%(target+1)
				if chapter not in seams: seams.append(chapter)
	for i in 4:
		var box: Rect2 = Rect2(nodes[i]-Vector2(48,8),Vector2(96,17))
		var here: bool = stage.zone==region and stage.room==i
		Copper.plate(self,box,Copper.ACTIVE if here else Copper.COAL,GOLD if here else FADE,4)
		_label(("在此 · " if here else "试炼 · " if i==2 else "")+z.rooms[i],box.position.x,box.position.y+12,10,GOLD if here else PAPER,96)
	_label("跨章",391,90,10,GOLD)
	_label("/".join(seams),379,109,9,MINT,78)
	_label(str(Book.atlas().mechanisms[region][1])+"  /  "+str(Book.atlas().mechanisms[region][2]) if unlocked else "击败前一区域的首领，解开此处的线结。",30,156,10)
	_label(z.memory if game.trials&(1<<region) else "完成当地试炼，收集一片记忆。每四片增加一颗心。",30,169,11,MINT)
	_label(Book.REWARDS[region] if done else "薄台：下＋跳可落下    门前停步通行",30,218,10,GOLD if done else FADE)

	_label("× 未开  /  底线 已获绣片",266,78,9,FADE,176)

func _world_doors() -> Dictionary:
	if not _atlas_edges.is_empty(): return _atlas_edges
	# Preserve both directed exits: a return can be open while outbound is gated.
	for room in Book.atlas().rooms:
		var src := int(float(room.id)/4.0)
		for door in room.doors:
			var dst := int(float(door.to)/4.0)
			if dst>=12 or dst==src: continue
			var edge := Vector2i(mini(src,dst),maxi(src,dst))
			if not _atlas_edges.has(edge): _atlas_edges[edge]=[]
			_atlas_edges[edge].append([src,dst,str(door.gate)])
	return _atlas_edges

func _world_passable(from: int,to: int,doors: Array) -> bool:
	for d in doors:
		if d[0]!=from or d[1]!=to: continue
		match d[2]:
			"open": return true
			"boss","won":
				if game.wins&(1<<from): return true
			"region":
				if game.wins&(1<<(maxi(from,to)-1)): return true
	return false

func _world_nodes() -> PackedVector2Array:
	return PackedVector2Array([Vector2(80,65),Vector2(184,65),Vector2(288,65),Vector2(392,65),
		Vector2(392,122),Vector2(288,122),Vector2(184,122),Vector2(80,122),
		Vector2(80,179),Vector2(184,179),Vector2(288,179),Vector2(392,179)])

func _world_box(index: int) -> Rect2:
	return Rect2(_world_nodes()[index]-Vector2(39,10),Vector2(78,21))

func _world_map() -> void:
	Copper.plate(self,Rect2(8,6,464,258),Copper.PANEL)
	_label("全境地图  /  十二道天痕",20,24,14,GOLD)
	Copper.label(self,font,"选择章节查看房间分布",311,23,10,FADE,144,true)
	draw_line(Vector2(21,31),Vector2(459,31),Copper.EDGE)
	var nodes := _world_nodes()
	var edges := _world_doors()
	for e: Vector2i in edges:
		var a := nodes[e.x]
		var b := nodes[e.y]
		var both := _world_passable(e.x,e.y,edges[e]) and _world_passable(e.y,e.x,edges[e])
		var near: bool = stage.zone in [e.x,e.y]
		var col := GOLD if near else Color("#ac8e68")
		var path := PackedVector2Array([a,b])
		if e.y-e.x>1:
			# A short detour lifts cross-chapter paths off the sequential row.
			var bias := -23.0 if is_equal_approx(a.y,b.y) else 0.0
			var xlead := (b.x-a.x)*.18
			path = PackedVector2Array([a,a+Vector2(xlead,bias),b+Vector2(-xlead,bias),b])
		for i in range(1,path.size()):
			if both: draw_line(path[i-1],path[i],col,1.3 if near else 1.0)
			else: draw_dashed_line(path[i-1],path[i],col,1.0,3.0,false)
	for i in 12:
		var box := _world_box(i)
		if i==stage.zone:
			draw_rect(Rect2(box.position+Vector2(5,4),Vector2(2,13)),GOLD)
			_label("在此",box.position.x,box.end.y+10,9,GOLD,box.size.x)
	_label("实线：双向可通    虚线：至少一侧受门槛限制",21,215,10,PAPER)

func _field() -> void:
	var f: Dictionary = stage.blueprint
	var g: Dictionary = f.geometry
	Copper.plate(self,Rect2(8,6,464,258),Copper.PANEL)
	_label("%02d  /  %s"%[stage.zone+1,f.name],20,24,14,GOLD)
	Copper.label(self,font,"房间地图",366,23,10,FADE,94,true)
	draw_line(Vector2(20,30),Vector2(460,30),Copper.EDGE)
	var area := Rect2(20,38,270,182)
	draw_rect(area,INK)
	for x in range(26,289,13):
		draw_line(Vector2(x,39),Vector2(x,219),Color(Copper.GRID,0.31))
	for y in range(44,219,13):
		draw_line(Vector2(21,y),Vector2(289,y),Color(Copper.GRID,0.31))
	draw_rect(area,Copper.EDGE,false,1)
	var scale_px := minf((area.size.x-16)/float(g.width),(area.size.y-16)/float(g.height))
	var offset := area.get_center()-Vector2(g.width,g.height)*scale_px*.5-Vector2(0,g.origin[1])*scale_px
	for b in g.beds:
		var cell := Vector2(g.cell[0],g.cell[1])
		var corner := Vector2(b[0],b[1])*cell+Vector2(0,g.origin[1])
		draw_rect(Rect2(offset+corner*scale_px,cell*scale_px),Color("#706049"))
	for step in 2:
		var seq: Array = g.solids if step==0 else g.rungs
		for s in seq:
			var box := Rect2(offset+Vector2(s[0],s[1])*scale_px,Vector2(s[2],s[3])*scale_px)
			if step==1: box.size.y=maxf(box.size.y,0.8)
			draw_rect(box,GOLD if step==1 else INK)
	_label("出口 / %d"%stage.exits.size(),306,49,11,GOLD)
	for i in stage.exits.size():
		var d: Dictionary = stage.exits[i]
		var unlocked: bool = stage.gate_open(d)
		var col := MINT if unlocked else RED
		var mark: Vector2 = offset+(Vector2(d.at)-Vector2(0,16))*scale_px
		if unlocked: draw_circle(mark,3,col)
		else:
			draw_rect(Rect2(mark-Vector2(3,3),Vector2(6,6)),Copper.VOID)
			draw_line(mark-Vector2(2,2),mark+Vector2(2,2),col)
			draw_line(mark+Vector2(2,-2),mark+Vector2(-2,2),col)
		_label(str(i+1),clampf(mark.x+5,area.position.x+2,area.end.x-9),maxf(area.position.y+10,mark.y-3),9,col)
		var row := Rect2(303,55+i*18,154,17)
		Copper.plate(self,row,Copper.COAL,Copper.GRID,3)
		_label("%d  %s"%[i+1,d.label],310,row.position.y+12,10,PAPER)
		Copper.label(self,font,"可通行" if unlocked else "× 未开",399,row.position.y+12,9,col,49,true)
	var at: Vector2 = offset+(stage.player.position-Vector2(0,17))*scale_px
	draw_circle(at,5.3,INK)
	draw_arc(at,4.7,0,TAU,16,GOLD,1.3)
	draw_circle(at,1.7,GOLD)
	var latch: Dictionary = g.shortcut
	if not latch.is_empty():
		var m := offset+Vector2(latch.lever[0],latch.lever[1]-18)*scale_px
		draw_line(m-Vector2(2,0),m+Vector2(2,0),GOLD)
		draw_line(m-Vector2(0,2),m+Vector2(0,2),GOLD)
	draw_arc(Vector2(27,232),3.2,0,TAU,12,GOLD,1)
	draw_circle(Vector2(27,232),.9,GOLD)
	_label("在此    × 未开    + 回路    横线：梯道",34,235,10,PAPER)

func _manual() -> void:
	Copper.plate(self,Rect2(22,13,436,244),Copper.PANEL)
	_label(("针 法  /  %s 轻击  %s 重击  %s 闪避"%[Pad.glyph(2),Pad.glyph(3),Pad.glyph(1)] if Pad.pad else "针 法    /    J 轻击     L 重击     K 闪避"),38,39,15,GOLD)
	_label("已习得 %d / 12"%Book.count(game.wins),341,38,11,MINT)
	if form_page>0:
		var lane := "ground" if form_page<=5 else "air"
		var index:= (form_page-1)%5
		var listed: Array=Forms.all().filter(func(r): return r.lane==lane)
		var title:="地面针谱 · 按住下＋轻 / 重起手，之后松下继续接招" if lane=="ground" else "空中针谱 · 在空中按下＋轻 / 重；再次按跳可踏空一次"
		_label(title,39,59,10,PAPER)
		_label("序列      招式           用途             学习条件",39,77,10,FADE)
		for i in 7:
			var at:=index*7+i
			if at>=listed.size(): break
			var r:Dictionary=listed[at]
			var y:=95+i*17
			var known:=Forms.tally(game.wins)>=int(r.gate)
			var col:=MINT if known else FADE
			_label(str(r.word).replace("L","轻").replace("H","重"),39,y,10,col)
			_label(str(r.name),155,y,11,col)
			_label(str(Forms.profile(r).desc),240,y,10,PAPER)
			_label("已学会" if known else "击败 %d 位首领"%int(r.gate),327,y,10,col)
		_label("%s %d / 5   ·   攻击期间可预输入下一段"%["地面" if lane=="ground" else "空中",index+1],39,211,10,PAPER)
		return
	var rows := [["轻 × 4    重 × 3","按住连打，命中后按跳跃可提前收招"],["轻 重","飞梭  ·  踏步斩，快速贴近"],["轻 轻 重   空中轻","挑月接浮绣  ·  挑起敌人，空中追斩"],["空中重","落针  ·  快速下坠，攻击脚下"],["重 轻   /   重 轻 重","引线拉回小怪，再接断经横扫"],["闪避后攻击","穿梭  ·  完美闪避或弹反后改为返照"],["轻 轻 轻 重","贯穿织  ·  击败守夜人后发射贯穿线"],["重 轻 重","补幕  ·  击败菌冠王后，命中回血，冷却 8 秒"]]
	for i in rows.size():
		_label(rows[i][0],39,62+i*20,11,MINT)
		_label(rows[i][1],163,62+i*20,11)

	_label("二段跳：空中再按跳  ·  V 形格栅：下＋跳  ·  翻页看新招",39,214,10,PAPER)

func _card() -> void:
	var heading: String = failure
	var line := "从这张地图重新开始，已获得的绣片与能力会保留。"
	var sub := "也可以回到地图，回访之前的区域。"
	if page=="ending":
		var full: bool = game.trials==4095
		heading = "双针同归" if full else "晨光入城"
		line = "十二片记忆完整了。她们终于一起回家。" if full else "天亮了。织的掌心，还留着一截温热的红线。"
		sub = "回访地图，或返回主菜单。" if full else "回访试炼，集齐十二片记忆后再走过最后的门。"
	Copper.plate(self,Rect2(23,57,434,157),Copper.PANEL)
	draw_line(Vector2(46,100),Vector2(434,100),Copper.EDGE)
	_label(heading,27,93,17,GOLD,426)
	_label(line,27,121,12,PAPER,426)
	_label(sub,27,146,10,MINT,426)
