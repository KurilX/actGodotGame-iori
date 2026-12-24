extends Control
## A walkable side street in a separate, paused-world layer. The combat room and its
## timers are never replaced. The stable bits are part of the existing campaign save.
const Pad := preload("res://src/ui/controller_input.gd")
const Art := preload("res://src/campaign/village_art.gd")
const NotebookMark := preload("res://src/ui/journal_style.gd")
const Copper := preload("res://src/ui/copper_ui.gd")
const Book := preload("res://src/campaign/book.gd")
const FontKit := preload("res://src/ui/game_font.gd")
const DB := "res://levels/villages.json"
const EXIT := Rect2(398,5,75,21)
const LEFT := Rect2(8,235,51,29)
const RIGHT := Rect2(65,235,51,29)
const ACT := Rect2(321,235,150,29)
const SKIP := Rect2(225,235,90,29)
const GIVEN := 1 << 8
static var entries: Array = []
signal crossed(zone_id: int, room_id: int)
signal departed
signal shop_requested
const ShopPaint := preload("res://src/ui/relic_panel.gd")

func at_stall() -> bool:
	return absf(wx-ShopPaint.STALL_X)<=float(data.talk_radius)
signal recorded(mask: int)

var data: Dictionary
var entry_side := -1 # -1 is journal-only; always return to the actual suspended host.
var passage_open := false
var area := 0
var notes := 0
var wx := 48.0
var camera_x := 0.0
var clock := 0.0
var gait := 0.0
var face := 1
var moving := false
var mode := "walk"
var speaker := -1
var lines: Array = []
var slide := 0
var beat := 0.0
var delivering := false
var lock := 0.0
var held := {}
var armed := ""
var landmark: Texture2D
var light_grade:=2
var street_field:=preload("res://src/campaign/shadow_field.gd").new()
var ferry_lamp:=-1
var atlas: Texture2D
var frames: SpriteFrames
var font := FontKit.get_font()

static func all() -> Array:
	if entries.is_empty():
		entries = JSON.parse_string(FileAccess.get_file_as_string(DB))
	return entries

static func by_zone(zone: int) -> Dictionary:
	for v in all():
		if int(v.zone)==zone: return v
	return {}

static func available(zone: int,wins: int) -> bool:
	return not by_zone(zone).is_empty() and (zone==0 or bool(wins & (1<<(zone-1))))

static func sign_x(zone: int,room: int) -> float:
	var v := by_zone(zone)
	if not v.is_empty():
		if room==int(v.room): return float(v.sign_x)
		if room==int(v.east_gate.room): return float(v.east_gate.sign_x)
	return -1.0

static func at_sign(stage: Node) -> bool:
	var v := by_zone(stage.zone)
	var x := sign_x(stage.zone,stage.room)
	if x<0 or stage.pending: return false
	var p: Node = stage.player
	return p.is_on_floor() and absf(p.position.x-x)<=v.sign_dx and absf(p.position.y-stage.ground(x))<=v.sign_dy

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	hide()

func enter(zone: int,saved: int,sprites: SpriteFrames,side := -1,unlocked := false) -> void:
	data = by_zone(zone)
	area = zone
	notes = saved & 511
	entry_side = side
	passage_open = unlocked
	wx = data.east_gate.x if side==1 else data.entry_x
	camera_x = clampf(wx-220,0,float(data.width)-480)
	clock = 0.0
	gait = 0.0
	face = 1
	moving = false
	speaker = -1
	mode = "walk"
	held.clear()
	armed = ""
	lock = 0.16
	frames = sprites
	atlas = Book.backdrop(area)
	_mount_street_lamps()
	var path:="res://art/hd2d/landmarks/zone_%02d.png" % (area+1)
	landmark=load(path) if light_grade>0 and ResourceLoader.exists(path) else null
	show()
	queue_redraw()

func depart() -> void:
	held.clear()
	armed = ""
	hide()
	departed.emit()

func ground_y(x: float) -> float:
	var path: Array = data.ground
	for i in range(1,path.size()):
		var a: Array = path[i-1]
		var b: Array = path[i]
		if x<=b[0]:
			return lerpf(a[1],b[1],clampf(inverse_lerp(a[0],b[0],x),0,1))
	return path.back()[1]

func _mount_street_lamps()->void:
	street_field.clear()
	ferry_lamp=-1
	for i in 8:
		var x:=52.+i*93.
		var y:=ground_y(x)
		if area==0:
			var cottage:=i%2==1
			var at:=Vector2(x+27.,y-29.-i%3*7.) if cottage else Vector2(x+10.,y-15.)
			street_field.add(at,126. if cottage else 112.,1.)
		else:
			var h:float=(26.+i%3*5.)*.77
			street_field.add(Vector2(x,y-h),118.,.80 if i in [0,2,5,7] else .0)
	if area==0:ferry_lamp=street_field.add(Vector2(40.,131.),128.,1.,true)

func _update_street_lamps(progress:float,finished:bool)->void:
	if area!=0:return
	for i in 8:
		var lamp=street_field.emitters[i]
		street_field.change(i,lamp.at,lamp.radius,1.,Art.lamp_is_on(i,progress,finished))
	var ferry:=Vector2(Art.ferry_x(progress,finished)+10.,131.+roundf(sin(clock*1.6)))
	street_field.change(ferry_lamp,ferry.round(),128.,1.,finished or progress>.25)

func _street_cast(at:Vector2,x:float,height:float)->void:
	if at.x < -72. or at.x > 552.:return
	var ground:=ground_y(x)
	Art.cast_street(self,at,x,height,street_field.sample(Vector2(x,ground),ground,height*.42),ground_y)
func gate_side() -> int:
	if absf(wx-float(data.entry_x))<=float(data.talk_radius): return 0
	if absf(wx-float(data.east_gate.x))<=float(data.talk_radius): return 1
	return -1

func near_actor() -> int:
	for i in data.npcs.size():
		if absf(wx-float(data.npcs[i].x))<=float(data.talk_radius): return i
	return -1

func _notification(what: int) -> void:
	if what==NOTIFICATION_APPLICATION_FOCUS_OUT:
		held.clear()
		armed = ""

func _process(dt: float) -> void:
	if not is_visible_in_tree(): return
	clock += dt
	lock = maxf(0.0,lock-dt)
	if mode=="walk":
		var axis := Input.get_axis("move_left","move_right")
		for val in held.values(): axis+=float(val)
		axis = clampf(axis,-1,1)
		var old := wx
		wx = clampf(wx+axis*120*dt,12,float(data.width)-12)
		moving = absf(old-wx)>0.01
		if moving:
			gait += absf(old-wx)*0.075
			face = 1 if wx>old else -1
		camera_x = roundf(clampf(wx-220,0,float(data.width)-480))
	elif mode=="show":
		beat += dt
		if beat>=4.5: advance()
	queue_redraw()

func _note(bits: int) -> void:
	var next := notes | bits
	if next!=notes:
		notes = next
		recorded.emit(notes)

func talk() -> void:
	if mode!="walk": return
	if at_stall():
		shop_requested.emit()
		return
	speaker = near_actor()
	if speaker<0:
		var gate := gate_side()
		if gate<0: return
		if entry_side<0 or gate==entry_side: depart()
		elif passage_open:
			held.clear()
			armed = ""
			hide()
			crossed.emit(area,int(data.east_gate.room) if gate==1 else int(data.room))
		return
	var n: Dictionary = data.npcs[speaker]
	var met := bool(notes & (1 << (area*3+speaker)))
	delivering = area==1 and speaker==1 and bool(notes & 2) and not bool(notes & GIVEN)
	if delivering:
		lines = ["瓷扣落进阿青的手心。她认出了扣眼上那半截青线。","「我还以为船再也不会回来。今夜这条桥，要给船留一盏灯。」"]
	elif area==0 and speaker==1 and notes&GIVEN:
		lines = ["「桥上回了两声？那是她说，收到了。」摆渡人把船头转向了晨光。"]
	else: lines = [n.again] if met else n.first
	mode = "talk"
	moving = false
	held.clear()
	slide = 0
	lock = 0.12

func advance() -> void:
	if mode=="talk":
		if slide+1<lines.size():
			slide += 1
		else:
			_note((1<<(area*3+speaker)) | (GIVEN if delivering else 0))
			var local_mask := 7<<(area*3)
			mode = "show" if (notes & local_mask)==local_mask and not bool(notes & (1<<(6+area))) else "walk"
			slide = 0
			beat = 0.0
	elif mode=="show":
		if slide==0:
			slide = 1
			beat = 0.0
		else: finish_show()
	lock = 0.12
	queue_redraw()

func finish_show() -> void:
	_note(1<<(6+area))
	mode = "walk"
	slide = 0
	beat = 0
	lock = 0.15

func back() -> void:
	if mode=="show": finish_show()
	elif mode=="talk":
		mode = "walk"
		lock = 0.15
	else: depart()

func _activate(cmd: String) -> void:
	if lock>0: return
	if cmd=="exit": depart()
	elif cmd=="back": back()
	elif cmd=="next":
		if mode=="walk": talk()
		else: advance()

func handle(e: InputEvent) -> void:
	if e is InputEventKey or e is InputEventJoypadButton:
		var cmd := ""
		if e is InputEventKey:
			if e.echo: return
			if e.keycode in [KEY_E,KEY_ENTER]: cmd = "next"
			elif e.keycode in [KEY_ESCAPE,KEY_M]: cmd = "back"
		else:
			if e.button_index in [JOY_BUTTON_A,JOY_BUTTON_RIGHT_SHOULDER]: cmd = "next"
			elif e.button_index in [JOY_BUTTON_B,JOY_BUTTON_START]: cmd = "back"
		if cmd.is_empty(): return
		if e.pressed: armed = cmd if lock<=0 else ""
		elif armed==cmd and (not e is InputEventJoypadButton or e.device==Pad.active_device):
			armed = ""
			_activate(cmd)
	elif e is InputEventScreenTouch or e is InputEventMouseButton:
		if e is InputEventMouseButton and (e.device==InputEvent.DEVICE_ID_EMULATION or e.button_index!=MOUSE_BUTTON_LEFT): return
		var id: int = e.index if e is InputEventScreenTouch else -1
		if e is InputEventScreenTouch and e.canceled:
			held.erase(id)
			if armed.begins_with(str(id)+":"): armed = ""
			return
		var pos: Vector2 = make_input_local(e).position
		var cmd := "exit" if EXIT.has_point(pos) else "next" if ACT.has_point(pos) else "back" if SKIP.has_point(pos) and mode!="walk" else ""
		if e.pressed:
			if lock>0: return
			if mode=="walk" and (LEFT.has_point(pos) or RIGHT.has_point(pos)):
				held[id] = -1 if LEFT.has_point(pos) else 1
			elif not cmd.is_empty(): armed = str(id)+":"+cmd
		else:
			held.erase(id)
			if armed.begins_with(str(id)+":"):
				var accept := armed==str(id)+":"+cmd and not cmd.is_empty()
				armed = ""
				if accept: _activate(cmd)
	elif e is InputEventScreenDrag:
		if held.has(e.index):
			var pos: Vector2 = make_input_local(e).position
			held[e.index] = -1 if LEFT.has_point(pos) else 1 if RIGHT.has_point(pos) else 0
	elif e is InputEventMouseMotion and e.device!=InputEvent.DEVICE_ID_EMULATION and held.has(-1):
		var pos: Vector2 = make_input_local(e).position
		held[-1] = -1 if LEFT.has_point(pos) else 1 if RIGHT.has_point(pos) else 0

func label(text: String,x: float,y: float,size_px: int,col: Color,w := -1) -> void:
	draw_string(font,Vector2(x,y),text,HORIZONTAL_ALIGNMENT_CENTER if w>0 else HORIZONTAL_ALIGNMENT_LEFT,w,size_px,col)

func button(r: Rect2,title: String,active := true,primary := false) -> void:
	Copper.button(self,font,r,title,active and (primary or r.has_point(get_local_mouse_position())),active)

func _draw() -> void:
	if not visible or data.is_empty(): return
	var cam := camera_x
	var u := 0.0
	if mode=="show":
		u = (slide+clampf(beat/4.5,0,1))*0.5
		var shot_time := smoothstep(0.0,1.0,clampf(beat/4.5,0,1))
		# First find the craftsperson, then track the reply along the river.
		cam = roundf(lerpf(camera_x,35.0,shot_time) if slide==0 else lerpf(118.0,240.0,shot_time))
	draw_rect(Rect2(0,0,480,270),Art.INK)
	draw_texture_rect(atlas,Rect2(-12-cam*0.06,18,520,185),false)
	draw_rect(Rect2(0,18,480,178),Color("#273749",0.25))
	if landmark:
		# Same architectural language on the far bank. Behind residents, street and UI.
		var x:=308.0-roundf(cam*.23)
		var hull:=Vector2(122,122) if area==0 else Vector2(144,144)
		draw_texture_rect(landmark,Rect2(Vector2(x,150)-hull*Vector2(.5,1),hull),false,Color(.76,.80,.88,.88))
	if light_grade==2:Art.air(self,area,cam,clock)
	var finished:=bool(notes & (1<<(6+area)))
	if light_grade==2:_update_street_lamps(u,finished)
	Art.street(self,area,cam,clock,u,finished,ground_y)
	for i in data.npcs.size():
		var px := float(data.npcs[i].x)
		if mode=="show":
			if i==2: px+=roundf(39.0*sin(u*PI))
			elif i==1: px-=roundf(19.0*sin(u*PI))
		if light_grade==2:_street_cast(Vector2(px-cam,ground_y(px)),px,22. if area*3+i==2 else 28.)
		Art.person(self,area*3+i,Vector2(px-cam,ground_y(px)),clock,sin(u*PI) if mode=="show" else 0.0)
	var stall := Vector2(ShopPaint.STALL_X-cam,ground_y(ShopPaint.STALL_X))
	draw_rect(Rect2(stall-Vector2(14,20),Vector2(28,19)),Copper.COAL)
	draw_line(stall-Vector2(15,20),stall+Vector2(15,-20),Copper.EDGE,3)
	for dx in [-10,0,10]:
		draw_line(stall+Vector2(dx-4,-22),stall+Vector2(dx,-27),Copper.GOLD,3)
	Copper.plate(self,Rect2(stall-Vector2(25,44),Vector2(50,14)))
	label("织物流商",stall.x-25,stall.y-33,9,Copper.GOLD,50)
	for side in [0,1]:
		var gx := float(data.entry_x if side==0 else data.east_gate.x)
		var at := Vector2(gx-cam,ground_y(gx))
		draw_line(at,at-Vector2(0,28),Art.GOLD,2)
		draw_rect(Rect2(at-Vector2(25,35),Vector2(50,13)),Art.INK)
		var dest := str(Book.zone(area).rooms[int(data.room if side==0 else data.east_gate.room)])
		label(dest,at.x-25,at.y-25,9,Art.GOLD,50)
	var clip := "run" if mode=="walk" and moving else "idle"
	var frame := int(gait if clip=="run" else clock*5)%frames.get_frame_count(clip)
	var hero := frames.get_frame_texture(clip,frame)
	var foot := Vector2(roundf(wx-cam),roundf(ground_y(wx)))
	if light_grade==2:_street_cast(foot,wx,39.)
	draw_set_transform(foot,0,Vector2(face,1))
	draw_texture_rect(hero,Rect2(-40,-80,80,80),false)
	draw_set_transform(Vector2.ZERO)
	if mode=="walk":
		for i in data.npcs.size():
			var px := float(data.npcs[i].x)
			var y := ground_y(px)-41
			var highlighted: bool = i==near_actor()
			Copper.plate(self,Rect2(px-cam-31,y-11,62,14),Copper.COAL,Copper.GOLD if highlighted else Copper.EDGE,3)
			label(data.npcs[i].name,px-cam-31,y,9,Copper.GOLD if highlighted else Copper.CREAM,62)
	draw_rect(Rect2(0,0,480,32),Copper.COAL)
	draw_line(Vector2(0,31),Vector2(480,31),Copper.EDGE)
	label(data.name,12,21,15,Copper.CREAM)
	label(data.subtitle,86,20,10,Copper.DIM)
	button(EXIT,"离开 "+Pad.glyph(1) if Pad.pad and mode=="walk" else "离开村庄")
	draw_rect(Rect2(0,199,480,71),Copper.VOID)
	Copper.plate(self,Rect2(7,202,466,65),Copper.PANEL)
	if mode=="walk":
		var i := near_actor()
		var side := gate_side()
		var gate := side>=0
		var other := gate and entry_side>=0 and entry_side!=side
		var text := "左右沿街走，到村民身旁交谈。"
		if notes & (1<<(6+area)): text = data.after
		if other: text = "沿村路前往另一处路牌。" if passage_open else "先在此章取得双结或试炼绣片。回程不受影响。"
		if at_stall(): text = "织物流商 · 可用探索获得的铜铢换取道具。"
		label(text,17,218,11,Copper.CREAM)
		button(LEFT,"左"); button(RIGHT,"右")
		var confirm := Pad.glyph(0) if Pad.pad else "E"
		button(ACT,("逛商店  "+confirm) if at_stall() else ("交谈  "+confirm) if i>=0 else (("穿村  "+confirm) if other and passage_open else "未解开" if other else "归途  "+confirm) if gate else "走近村民 / 摊位",i>=0 or gate or at_stall())
		label("%d / 3  村中见闻"%Book.count((notes>>(area*3)) & 7),130,254,10,Copper.GOLD)
	else:
		var heading: String = data.event if mode=="show" else data.npcs[speaker].name
		var body: String = data.shots[slide] if mode=="show" else str(lines[slide])
		var total: int = data.shots.size() if mode=="show" else lines.size()
		NotebookMark.diamond(self,Vector2(19,213),3,Copper.GOLD)
		label(heading,28,217,11,Copper.GOLD)
		Copper.label(self,font,"%02d / %02d"%[slide+1,total],368,217,9,Copper.DIM,92,true)
		label(body,19,231,11,Copper.CREAM)
		button(SKIP,("跳过演出" if mode=="show" else "收起")+(" "+Pad.glyph(1) if Pad.pad else ""))
		button(ACT,("下一幕  " if mode=="show" else "继续  ")+(Pad.glyph(0) if Pad.pad else "" if Pad.touch else "Enter"),true,true)
