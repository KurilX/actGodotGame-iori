extends Control
## Overlay and controller for the route map, story cards and quick retry.
const Pad := preload("res://src/ui/controller_input.gd")
const Village := preload("res://src/campaign/village.gd")
const VISIT := Rect2(340,34,132,22)
var village := Village.new()
const Book := preload("res://src/campaign/book.gd")
const Cinematic := preload("res://src/campaign/cutscene.gd")
const Notebook := preload("res://src/ui/journal_style.gd")
const NEXT := Rect2(280,237,97,28)
const SKIP := Rect2(383,237,81,28)
var reel := Cinematic.new()
var playing := false
var pad_armed := -1
var touch_at := -10000
const FontKit := preload("res://src/ui/game_font.gd")
const INK := Color("#0a1023")
const PAPER := Color("#fff2d8")
const GOLD := Color("#ffd189")
const FADE := Color("#acbdd7")
const MINT := Color("#92efe3")
const RED := Color("#ff8b97")
const PAUSE := Rect2(418,5,56,21)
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
var hint := ""
var hint_t := 0.0
var keys := []
var was_touch := false

func _controller_reset() -> void:
	pad_armed = -1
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
	if start: open("story")

func say(label: String,seconds: float) -> void:
	msg = label
	msg_t = seconds

func open(mode: String) -> void:
	if not is_instance_valid(stage): return
	if page=="":
		was_touch = game._touch.visible
		game._touch._release_all()
		game._touch.visible = false
		game._panel.set_process_unhandled_input(false)
	page = mode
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
	village.enter(zone,game.village_notes,sprite.sprite_frames,side,unlocked)

func close() -> void:
	if Pad.pad and is_instance_valid(stage): stage.player.suppress_modal_inputs()
	pad_armed = -1
	village.hide()
	if page!="":
		game._touch.visible = was_touch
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
	var finger: bool = e is InputEventScreenTouch and e.pressed
	var mouse: bool = e is InputEventMouseButton and e.button_index==MOUSE_BUTTON_LEFT and e.pressed
	if finger: touch_at = Time.get_ticks_msec()
	if mouse and e.device==InputEvent.DEVICE_ID_EMULATION and Time.get_ticks_msec()-touch_at<500:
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
						JOY_BUTTON_START: k = KEY_M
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
		if Village.at_sign(stage) and ((click and VISIT.has_point(local_pos)) or k in [KEY_E,KEY_UP]):
			visit(stage.zone,true)
			get_viewport().set_input_as_handled()
		elif k in [KEY_F1,KEY_TAB]:
			open("manual")
			get_viewport().set_input_as_handled()
		elif k in [KEY_ESCAPE,KEY_M] or (click and PAUSE.has_point(local_pos)):
			open("route")
			get_viewport().set_input_as_handled()
		return
	get_viewport().set_input_as_handled()
	if not click and k==KEY_NONE: return
	if lock>0: return
	if click:
		if page=="route":
			for i in 12:
				if _tab(i).has_point(local_pos):
					_select("region"+str(i))
					return
		for item in keys:
			if item[0].has_point(local_pos):
				_select(item[1])
				return
		return
	if k in [KEY_ESCAPE,KEY_M,KEY_TAB,KEY_F1]:
		if page=="route" and stage.pending: open("failed")
		elif page=="failed": _select("again")
		elif page=="ending": _select("menu")
		elif page=="field" or (page=="manual" and not k in [KEY_F1,KEY_TAB]): open("route")
		else: close()
		return
	if page=="route" and k in [KEY_LEFT,KEY_A,KEY_RIGHT,KEY_D]:
		region = posmod(region+(-1 if k in [KEY_LEFT,KEY_A] else 1),12)
		cursor = 1
		_sync_choices()
		return
	if keys.is_empty(): return
	if k in [KEY_UP,KEY_W]: cursor = posmod(cursor-1,keys.size())
	if k in [KEY_DOWN,KEY_S]: cursor = posmod(cursor+1,keys.size())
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
	else: close()
	queue_redraw()

func _select(action: String) -> void:
	if action=="resume" and stage.pending: action = "again"
	if action.begins_with("region"):
		region = int(action.substr(6))
		cursor = 1
		_sync_choices()
		return
	match action:
		"visit":
			if page=="route": visit(region)
		"field": open("field")
		"manual": open("manual")
		"route": open("route")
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
		"route":
			var unlocked: bool = region==0 or bool(game.wins & (1<<(region-1)))
			var done: bool = bool(game.wins & (1<<region))
			_row(Rect2(28,227,66,23),"继续","resume")
			_row(Rect2(98,227,66,23),"回访","home",unlocked)
			_row(Rect2(168,227,66,23),"试炼","trial",unlocked)
			_row(Rect2(238,227,66,23),"再战","duel",done)
			_row(Rect2(308,227,66,23),"招式","manual")
			_row(Rect2(378,227,72,23),"主菜单","menu")
			if not Village.by_zone(region).is_empty():
				_row(Rect2(29,181,126,23),"访村  ·  "+str(Village.by_zone(region).name),"visit",unlocked and not stage.pending)
			_row(Rect2(253,191,63,23),"光影 "+["关","柔和","氛围"][game.chapter_light_grade],"light")
			_row(Rect2(320,191,63,23),"震屏  "+("开" if game.shake_on else "关"),"shake")
			_row(Rect2(387,191,64,23),"配乐  "+("关" if AudioServer.is_bus_mute(AudioServer.get_bus_index("BGM")) else "开"),"sound")
			_row(Rect2(158,181,92,23),"本室地图","field")
		"field":
			_row(Rect2(320,193,105,23),"章节地图","route")
			_row(Rect2(320,222,105,23),"继续","resume")
		"manual":
			_row(Rect2(183,220,114,24),"返回地图","route")
		"failed":
			_row(Rect2(92,166,93,26),"重试","again")
			_row(Rect2(192,166,95,26),"地图","route")
			_row(Rect2(294,166,94,26),"离开试炼" if stage.room==2 else "主菜单","exit" if stage.room==2 else "menu")
		"ending":
			_row(Rect2(128,166,105,26),"回访地图","route")
			_row(Rect2(247,166,105,26),"主菜单","menu")
	cursor = clampi(cursor,0,maxi(0,keys.size()-1))

func _button(rect: Rect2,s: String,action: String,enabled := true) -> void:
	var focused: bool = not keys.is_empty() and keys[clampi(cursor,0,keys.size()-1)][1]==action
	var on := enabled and (focused or (not Pad.pad and rect.has_point(get_local_mouse_position())))
	draw_rect(rect,Color("#384158") if on else Color("#121f36"))
	draw_rect(rect,GOLD if on else Color("#374460"),false,1)
	_label(s,rect.position.x,rect.get_center().y+4,11,GOLD if on else PAPER if enabled else Color("#69728b"),rect.size.x)

func _draw() -> void:
	if not is_instance_valid(stage): return
	if page=="village": return
	if playing:
		_draw_reel()
		return
	var p: Node = stage.player
	var z: Dictionary = stage.region
	var b: Node = stage.boss if is_instance_valid(stage.boss) else null
	var battling: bool = b!=null and not stage.boss_won
	draw_rect(Rect2(6,5,80,23),Color(INK,0.86))
	for i in p.max_life:
		var x: int = 14+i*9
		var c := RED if i<p.get_hearts() else Color("#495171")
		draw_colored_polygon(PackedVector2Array([Vector2(x-4,14),Vector2(x,9),Vector2(x+4,14),Vector2(x,20)]),c)
		draw_rect(Rect2(x-1,12,1,2),PAPER)
	draw_rect(Rect2(11,23,70,2),Color("#344966"))
	draw_rect(Rect2(11,23,70*clampf(1-p._dash_cd/0.48,0,1),2),MINT)
	draw_rect(PAUSE,Color(INK,0.9))
	var pause_hint := "地图 "+(Pad.glyph(6) if Pad.pad else "M")
	var pause_size := 10
	while pause_size>7 and font.get_string_size(pause_hint,HORIZONTAL_ALIGNMENT_LEFT,-1,pause_size).x>54: pause_size -= 1
	_label(pause_hint,418,19,pause_size,PAPER,56)
	if battling:
		draw_rect(Rect2(91,3,321,29),Color(INK,0.89))
		var callout: String = ("秘技" if b.move=="绝" else b.LABEL.get(b.move,"")) if b.beat==b.Beat.TELL else "破势" if b.beat==b.Beat.STUN else ""
		_label("%s   /   %s   %s"%[z.boss,["壹","贰","叁"][b.phase-1],callout],91,16,11,GOLD,321)
		draw_rect(Rect2(100,21,302,5),Color("#623545"))
		draw_rect(Rect2(100,21,302*b.hp/float(b.max_hp),5),RED)
		for x in [200,301]: draw_rect(Rect2(x,21,2,5),INK)
	else:
		draw_rect(Rect2(91,5,320,21),Color(INK,0.78))
		_label("%02d  %s · %s"%[stage.zone+1,z.name,z.rooms[stage.room]],98,19,10,stage.light)
		_label(stage.goal,248,19,10,GOLD,161)
	if msg_t>0:
		var w := minf(452,font.get_string_size(msg,HORIZONTAL_ALIGNMENT_LEFT,-1,11).x+26)
		draw_rect(Rect2(240-w/2,37,w,19),Color(INK,0.88))
		_label(msg,0,50,11,GOLD,480)
	if stage.zone==0 and stage.room==0 and time_hint():
		var x: float = p.position.x
		hint = "A / D 移动   空格跳跃   J 轻击   L 重击   K 闪避" if x<201 else "高台停留进入试炼   ·   沿地面向右走主线" if x<390 else "轻轻重 挑空    重轻 引线    M 查看招式"
		if Pad.pad: hint = ("摇杆移动  %s 跳  %s 轻击  %s 重击  %s 闪避"%[Pad.glyph(0),Pad.glyph(2),Pad.glyph(3),Pad.glyph(1)]) if x<201 else hint.replace("M 查看招式",Pad.glyph(4)+" 查看招式")
		elif game._touch.visible: hint = "左侧移动    右侧跳跃、闪避和轻重攻击" if x<201 else "跳到金色高台停留进入试炼"
	if hint_t>0 or time_hint():
		var y := 63 if game._touch.visible else 243
		draw_rect(Rect2(74,y,332,18),Color(INK,0.82))
		_label(hint,74,y+13,10,PAPER,332)
	if page=="" and Village.at_sign(stage):
		draw_rect(VISIT,INK)
		draw_rect(VISIT,GOLD,false,1)
		_label(("访村  "+Pad.glyph(5)+" / ↑" if Pad.pad else "访村  E / 上"),VISIT.position.x,49,11,GOLD,int(VISIT.size.x))
	if page!="":
		draw_rect(Rect2(0,0,480,270),Color(INK,0.78))
		match page:
			"field": _field()
			"route": _route()
			"manual": _manual()
			_: _card()
		for row in _rows: _button(row[0],row[1],row[2],row[3])
		if Pad.pad and page in ["route","field","manual"]:
			_label("↑↓ 选择   ←→ 章节   %s 确认  %s 返回"%[Pad.glyph(0),Pad.glyph(1)] if page=="route" else "%s 确认  %s 返回"%[Pad.glyph(0),Pad.glyph(1)],20,266,9,FADE,440)
	if fade>0: draw_rect(Rect2(0,0,480,270),Color(INK,fade/0.36))

func _draw_reel() -> void:
	Notebook.page(self,Vector2(480,270))
	var title: String = "记忆绣片" if page=="memory" else "针路"
	Notebook.label(self,font,"%02d   %s  /  %s"%[stage.zone+1,stage.region.name,title],Vector2(23,17),11,Notebook.MUTED)
	Notebook.label(self,font,"织的手记",Vector2(389,17),10,Notebook.MUTED)
	draw_line(Vector2(21,24),Vector2(429,24),Notebook.RULING,1)
	var photo := Rect2(21,35,273,190)
	Notebook.card(self,photo)
	reel.paint(self,Rect2(26,40,261,164))
	Notebook.tape(self,107,30)
	var place: String = str(stage.region.rooms[stage.room])
	Notebook.label(self,font,"%s  /  %s"%[stage.region.name,place],Vector2(29,217),10,Notebook.MUTED)
	var note := Rect2(252,53,213,180)
	Notebook.card(self,note)
	draw_rect(Rect2(252,53,213,3),Notebook.RED)
	for y in [117,138,159,180,201,222]:
		draw_line(Vector2(253,y),Vector2(464,y),Color(Notebook.RULING,0.34),1)
	Notebook.portrait(self,Rect2(264,66,29,29))
	var author := "织的记忆" if page=="memory" else "织的手记"
	Notebook.label(self,font,author,Vector2(302,79),13)
	Notebook.label(self,font,reel.heading(),Vector2(302,95),10,Notebook.MUTED,153)
	Notebook.lines(self,font,reel.caption(),Vector2(265,134),186,14,21)
	var n := reel.shots.size()
	var stamp := Rect2(419,199,34,21)
	draw_rect(stamp,Notebook.RED,false,1)
	Notebook.center(self,font,"%02d"%(stage.zone+1),stamp,11,Notebook.RED)
	Notebook.label(self,font,"%02d / %02d"%[reel.index+1,n],Vector2(266,216),10,Notebook.MUTED)
	for i in n:
		draw_rect(Rect2(326+17*i,210,12,2),Notebook.RED if i<=reel.index else Notebook.RULING)
	var over_skip := not Pad.pad and SKIP.has_point(get_local_mouse_position())
	Notebook.action(self,font,NEXT,("下一幕 " if reel.index+1<n else "继续 ")+(Pad.glyph(0) if Pad.pad else "Enter"),not over_skip and pad_armed!=JOY_BUTTON_B)
	Notebook.action(self,font,SKIP,"跳过 "+(Pad.glyph(1) if Pad.pad else "Esc"),over_skip or pad_armed==JOY_BUTTON_B)

func time_hint() -> bool:
	return stage.zone==0 and stage.room==0 and stage.time<31

func _route() -> void:
	var z := Book.zone(region)
	var unlocked: bool = region==0 or bool(game.wins & (1<<(region-1)))
	var done := bool(game.wins & (1<<region))
	draw_rect(Rect2(16,10,448,250),Color(INK,0.97))
	_label("针 路    /    %02d  %s"%[region+1,z.name],30,33,15,GOLD)
	_label("首领  %d / 12     绣片  %d / 12"%[Book.count(game.wins),Book.count(game.trials)],293,32,10,MINT)
	for i in 12:
		var rect := _tab(i)
		var c := GOLD if region==i else MINT if game.wins&(1<<i) else FADE
		draw_rect(rect,Color("#223148"))
		draw_rect(rect,c,false,1)
		_label("%02d"%(i+1),rect.position.x,59,11,c,32)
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
		draw_rect(box,Color("#344058") if here else INK)
		draw_rect(box,GOLD if here else FADE,false,1)
		_label(("在此 · " if here else "试炼 · " if i==2 else "")+z.rooms[i],box.position.x,box.position.y+12,10,GOLD if here else PAPER,96)
	_label("跨章",391,90,10,GOLD)
	_label("/".join(seams),379,109,9,MINT,78)
	_label(str(Book.atlas().mechanisms[region][1])+"  /  "+str(Book.atlas().mechanisms[region][2]) if unlocked else "击败前一区域的首领，解开此处的线结。",30,156,10)
	_label(z.memory if game.trials&(1<<region) else "完成当地试炼，收集一片记忆。每四片增加一颗心。",30,169,11,MINT)
	_label(Book.REWARDS[region] if done else "薄台：下＋跳可落下    门前停步通行",30,218,10,GOLD if done else FADE)


func _field() -> void:
	var f: Dictionary=stage.blueprint
	var g: Dictionary=f.geometry
	draw_rect(Rect2(16,10,448,250),Color(INK,.98))
	_label("%02d  /  %s"%[stage.zone+1,f.name],30,33,15,GOLD)
	var area:=Rect2(29,47,280,164)
	draw_rect(area,INK)
	var scale_px:=minf((area.size.x-8)/float(g.width),(area.size.y-8)/float(g.height))
	var offset:=area.get_center()-Vector2(g.width,g.height)*scale_px*.5-Vector2(0,g.origin[1])*scale_px
	for b in g.beds:
		var cell:=Vector2(g.cell[0],g.cell[1])
		var corner:=Vector2(b[0],b[1])*cell+Vector2(0,g.origin[1])
		draw_rect(Rect2(offset+corner*scale_px,cell*scale_px),stage.mid.lerp(stage.light,.19))
	for step in 2:
		var seq: Array=g.solids if step==0 else g.rungs
		for s in seq:
			var box:=Rect2(offset+Vector2(s[0],s[1])*scale_px,Vector2(s[2],s[3])*scale_px)
			if step==1: box.size.y=maxf(box.size.y,.8)
			draw_rect(box,stage.light if step==1 else INK)
	for i in stage.exits.size():
		var d: Dictionary=stage.exits[i]
		var col:=MINT if stage.gate_open(d) else RED
		var mark: Vector2=offset+(Vector2(d.at)-Vector2(0,16))*scale_px
		draw_circle(mark,3,col)
		_label(str(i+1),mark.x+4,mark.y,8,col)
		_label("%d. %s"%[i+1,d.label],319,65+19*i,10,col)
	_label("出口",319,48,10,GOLD)
	var at: Vector2=offset+(stage.player.position-Vector2(0,17))*scale_px
	draw_arc(at,4.7,0,TAU,16,GOLD,1.3)
	draw_circle(at,1.7,GOLD)
	var latch: Dictionary=g.shortcut
	if not latch.is_empty():
		var m:=offset+Vector2(latch.lever[0],latch.lever[1]-18)*scale_px
		draw_line(m-Vector2(2,0),m+Vector2(2,0),GOLD)
		draw_line(m-Vector2(0,2),m+Vector2(0,2),GOLD)
	_label("金色  在此 / 回路    红色  未开",30,228,10,PAPER)

func _manual() -> void:
	draw_rect(Rect2(22,13,436,244),INK)
	_label(("针 法  /  %s 轻击  %s 重击  %s 闪避"%[Pad.glyph(2),Pad.glyph(3),Pad.glyph(1)] if Pad.pad else "针 法    /    J 轻击     L 重击     K 闪避"),38,39,15,GOLD)
	_label("已习得 %d / 12"%Book.count(game.wins),341,38,11,MINT)
	var rows := [["轻 × 4    重 × 3","按住连打，命中后按跳跃可提前收招"],["轻 重","飞梭  ·  踏步斩，快速贴近"],["轻 轻 重   空中轻","挑月接浮绣  ·  挑起敌人，空中追斩"],["空中重","落针  ·  快速下坠，攻击脚下"],["重 轻   /   重 轻 重","引线拉回小怪，再接断经横扫"],["闪避后攻击","穿梭  ·  完美闪避或弹反后改为返照"],["轻 轻 轻 重","贯穿织  ·  击败守夜人后发射贯穿线"],["重 轻 重","补幕  ·  击败菌冠王后，命中回血，冷却 8 秒"]]
	for i in rows.size():
		_label(rows[i][0],39,62+i*20,11,MINT)
		_label(rows[i][1],163,62+i*20,11)

func _card() -> void:
	var heading: String = failure
	var line := "从这张地图重新开始，已获得的绣片与能力会保留。"
	var sub := "也可以回到地图，回访之前的区域。"
	if page=="ending":
		var full: bool = game.trials==4095
		heading = "双针同归" if full else "晨光入城"
		line = "十二片记忆完整了。她们终于一起回家。" if full else "天亮了。织的掌心，还留着一截温热的红线。"
		sub = "回访地图，或返回主菜单。" if full else "回访试炼，集齐十二片记忆后再走过最后的门。"
	draw_rect(Rect2(23,57,434,157),Color(INK,0.97))
	draw_rect(Rect2(27,61,426,149),Color(stage.light,0.43),false,1)
	_label(heading,27,93,17,GOLD,426)
	_label(line,27,121,12,PAPER,426)
	_label(sub,27,146,10,MINT,426)
