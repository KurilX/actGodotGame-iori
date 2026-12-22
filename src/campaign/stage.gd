extends Node2D
const Village := preload("res://src/campaign/village.gd")
const Book := preload("res://src/campaign/book.gd")
const Foe := preload("res://src/campaign/foe.gd")
const Eye := preload("res://src/campaign/eye.gd")
const Stone := preload("res://src/campaign/stone.gd")
const Scape := preload("res://src/campaign/scape.gd")
const Hazard := preload("res://src/campaign/hazard.gd")
const Sparks := preload("res://src/campaign/sparks.gd")
const Feedback := preload("res://src/world/needle_feedback.gd")
var feedback: Node2D
const FontKit := preload("res://src/ui/game_font.gd")
const PLAYER := preload("res://scenes/player/player.tscn")
signal travel(index: int, map: int, entry: int)
signal failed(reason: String)
signal completed
signal challenge_won
signal message(text: String, seconds: float)
var zone: int
var room: int
var entry := 0
var cleared := false
var replay := false
var region: Dictionary
var audio: Node
const Machine := preload("res://src/campaign/atlas_field.gd")
var blueprint: Dictionary
var machine: Node2D
var world_wins := 0
var world_trials := 0
var gold_paths := 0
var knot_paths := 0
var arrival_lock := -1
var trial_limit: float
signal path_opened(zone_id: int, gate_room: int)
var pattern: String
var width: int
var player: CharacterBody2D
var eye: Camera2D
var boss: CharacterBody2D
var tiles: Array[Rect2] = []
var exits: Array = []
var knots: Array[Vector2] = []
var high_route: Array[Vector2] = []
var lanterns: Array[Vector2] = []
var lifted := false
var seals := 0
var needed := 0
var light: Color
var dark: Color
var mid: Color
var time := 0.0
var combo := 0
var gap := 0.0
var enemies := 0
var elapsed := 0.0
var running := false
var trial_clear := false
var travel_t := 0.0
var end_t := 0.0
var wait_end_release := false
var goal := ""
var pending := false
var last_notice := -5.0
var branch: Vector2
var checkpoint := Vector2.ZERO
var wave := 0
var boss_won := false

func ground(x: float) -> float:
	return Book.BASE-24*int(pattern[clampi(floori(x/Book.STEP),0,pattern.length()-1)])

func point(i: int) -> Vector2:
	var x := (i+0.5)*Book.STEP
	return Vector2(x,ground(x))

func _ready() -> void:
	region = Book.zone(zone)
	blueprint = Book.field(zone,room)
	pattern = blueprint.floor
	trial_limit = float(region.limit)
	if room==2 and str(region.trial)=="疾行":
		trial_limit += (pattern.length()-str(region.maps[room]).length())*0.92
	width = pattern.length()*Book.STEP
	light = Color(region.palette[0])
	mid = Color(region.palette[1])
	dark = Color(region.palette[2])
	var a := 0
	for i in range(1,pattern.length()+1):
		if i==pattern.length() or pattern[i]!=pattern[a]:
			var y := ground(a*Book.STEP)
			_surface(Rect2(a*Book.STEP,y,(i-a)*Book.STEP,380-y))
			a = i
	_wall(-8)
	_wall(width+8)
	for ledge in blueprint.ledges:
		_surface(Rect2(ledge[0],ledge[1],ledge[2],7))
	branch = anchor("fork")
	for i in blueprint.doors.size():
		var door: Dictionary = blueprint.doors[i]
		var target := int(door.to)
		var slot := str(door.slot)
		var label := "终章" if target>=48 else str(Book.zone(target/4).rooms[target%4])
		var dest := anchor(slot)
		exits.append({"at":dest,"zone":int(target/4),"room":target%4,"entry":int(door.entry),
			"label":label,"branch":slot not in ["west","east"],"gate":door.gate,"slot":slot})
	if room==0:
		knots.append(point(2)-Vector2(0,26))
		var upper: Array = blueprint.lamps[1]
		knots.append(Vector2(upper[0],upper[1])-Vector2(0,26))
		needed = 2
		if knot_paths & (1<<zone):
			knots.clear()
			seals = 2
	elif room==1:
		needed = 2
		for p in blueprint.lamps: lanterns.append(Vector2(p[0],p[1])-Vector2(0,22))
		for r in blueprint.ledges:
			if int(r[3])==3: high_route.append(Vector2(r[0]+r[2]*0.5,r[1]))
		if gold_paths & (1<<zone): seals = 2
	if room==2 and (world_trials & (1<<zone)): trial_clear = true
	_build_player()
	var back := preload("res://src/campaign/atlas_backwork.gd").new()
	back.stage = self
	back.z_index = -6
	add_child(back)
	var stone := Stone.new()
	stone.stage = self
	stone.z_index = -4
	add_child(stone)
	for front in [false,true]:
		var layer := CanvasLayer.new()
		layer.layer = 3 if front else -10
		add_child(layer)
		var sky := Scape.new()
		sky.stage = self
		sky.foreground = front
		layer.add_child(sky)
	_encounters()
	_features()
	machine = Machine.new()
	machine.configure(self,Book.atlas().mechanisms[zone])
	add_child(machine)
	_update_goal()

func _wall(x: int) -> void:
	_surface(Rect2(x-8,-300,16,700),false)

func _surface(r: Rect2,art := true) -> void:
	if art: tiles.append(r)
	var wall := StaticBody2D.new()
	if r.size.y<12: wall.set_meta("atlas_one_way",true)
	var collider := CollisionShape2D.new()
	collider.shape = RectangleShape2D.new()
	collider.shape.size = r.size
	collider.one_way_collision = r.size.y<12
	wall.position = r.get_center()
	wall.add_child(collider)
	add_child(wall)

func anchor(slot: String) -> Vector2:
	var v: Array = blueprint.anchors[slot]
	return Vector2(v[0],v[1])

func gate_open(door: Dictionary) -> bool:
	match str(door.gate):
		"knots": return seals>=needed or bool(knot_paths & (1<<zone))
		"seals": return seals>=needed or bool(gold_paths & (1<<zone))
		"boss": return boss_won
		"won": return bool(world_wins & (1<<zone))
		"trial": return trial_clear
		"ribbon_seals": return (trial_clear or bool(world_trials & (1<<zone))) and (bool(gold_paths & (1<<zone)) or bool(world_wins & (1<<zone)))
		"region": return bool(world_wins & (1<<(maxi(zone,int(door.zone))-1)))
	return true

func _latch() -> void:
	if needed==0 or seals<needed: return
	if room==0 and not (knot_paths & (1<<zone)):
		knot_paths |= 1<<zone
		path_opened.emit(zone,room)
	if room==1 and not (gold_paths & (1<<zone)):
		gold_paths |= 1<<zone
		path_opened.emit(zone,room)

func _take_lanterns() -> void:
	if lifted: return
	for lamp in lanterns:
		if (player.position-Vector2(0,19)).distance_to(lamp)>24: continue
		lanterns.erase(lamp)
		Sparks.burst(self,lamp,Color("#ffe68a"))
		sound("pickup")
		if lanterns.is_empty():
			lifted = true
			seals = mini(needed,seals+1)
			player.heal(2)
			notice("双灯长明   ·   破除一印，回复两心",2.1)
		else: notice("天灯  1 / 2     ·    再点亮一盏可破印",2.0)
		break

func _build_player() -> void:
	player = PLAYER.instantiate()
	player.habitat = zone
	checkpoint = Vector2(78,ground(78))
	if entry==1: checkpoint = Vector2(width-83,ground(width-83))
	if entry==2: checkpoint = anchor("fork")
	if entry==3:
		var sign_x := Village.sign_x(zone,room)
		if sign_x>=0: checkpoint = Vector2(sign_x,ground(sign_x))
	if entry>=10 and entry-10<exits.size():
		arrival_lock = entry-10
		checkpoint = exits[arrival_lock].at
		if exits[arrival_lock].slot=="west": checkpoint = point(0)+Vector2(27,0)
		if exits[arrival_lock].slot=="east": checkpoint = point(pattern.length()-1)-Vector2(27,0)
	player.position = checkpoint-Vector2(0,1)
	player.z_index = 9
	add_child(player)
	var silk := preload("res://src/campaign/silk.gd").new()
	silk.player = player
	add_child(silk)
	eye = Eye.new()
	eye.limit_left = 0
	eye.limit_right = width
	eye.limit_top = -200
	eye.limit_bottom = 355
	eye.position = Vector2(0,-63)
	eye.position_smoothing_enabled = true
	eye.position_smoothing_speed = 11
	player.add_child(eye)
	eye.make_current()
	eye.reset_smoothing()
	feedback = Feedback.new()
	feedback.name = "NeedleFeedback"
	add_child(feedback)
	feedback.bind(player,eye,audio)
	player.stitch_step.connect(_spin)
	player.pulse.connect(_pulse)
	player.hit_landed.connect(_impact)
	player.damaged.connect(_hurt)
	player.technique.connect(func(label): notice(label,0.54))
	player.parried.connect(func(_p): sound("parry"))
	player.perfect_dodge.connect(func(): notice("完美闪避    ·    返照就绪",0.7))

func _encounters() -> void:
	var n := pattern.length()
	if room==3:
		if not cleared or replay:
			boss = _spawn(3,4)
		else:
			boss_won = true
		return
	if room==2:
		if trial_clear or region.trial=="守望": return
		if region.trial=="疾行":
			_spawn(1,6)
			return
		for idx in [3,5,n-5,n-3]: _spawn((idx+zone)%3,idx)
		return
	if room==0:
		if zone==0:
			var dummy := preload("res://src/world/training_dummy.gd").new()
			dummy.position = point(1)
			add_child(dummy)
		_spawn(0,4)
		_spawn(1,6)
		_spawn(2,n-4)
		if zone>2: _spawn(zone%2,n-2)
	else:
		for i in [2,4,n-6,n-4,n-2]:
			var marked: bool = i==4 or i==n-4
			var enemy := _spawn(2 if marked else (i+zone+1)%2,i)
			enemy.marked = marked

func _spawn(role: int,idx: int) -> CharacterBody2D:
	var foe := Foe.new()
	foe.role = role
	foe.position = point(idx)-Vector2(0,2)
	foe.died.connect(_dead)
	add_child(foe)
	enemies += 1
	return foe

func _features() -> void:
	if room==3:
		if zone>=2 and not boss_won:
			danger(boss,218+zone*13,34,40 if zone%2 else 78,1.28,true)
		return
	if zone in [2,5,6,8,9,10] or room==2:
		for i in range(3,pattern.length()-2,4):
			if room==0 and i==3: continue
			danger(self,point(i).x,32,80 if zone in [8,10] else 27,0.86+0.12*(i%3),true)

func danger(source: Node,x: float,w: float,h: float,delay: float,repeats := false) -> void:
	var d := Hazard.new()
	d.source = source
	d.player = player
	d.box = Rect2(x-w/2,ground(x)-h,w,h)
	d.delay = delay
	d.repeats = repeats
	d.color = light
	d.z_index = 7
	add_child(d)

func _spin(at: Vector2) -> void:
	var silk := preload("res://src/campaign/bridge.gd").new()
	silk.position = at
	silk.color = light
	add_child(silk)
	sound("parry",-10)
	notice("踏线",0.45)

func _pulse(at: Vector2,radius: float,power: int) -> void:
	eye.shake(2.4,0.12)
	Sparks.burst(self,at,light,1.9)
	for target in get_tree().get_nodes_in_group("enemy"):
		if target.position.distance_to(at)<radius: target.take_hit(power,at.x)

func _impact(_foe: Node,_damage: int) -> void:
	# A trial counts every confirmed target, independent of cosmetic voice limiting.
	if room==2 and running:
		combo += 1
		gap = 2.3
		if region.trial=="连击" and combo>=6: _win()

func _hurt(_damage: int) -> void:
	eye.shake(3.5,0.16)
	Sparks.burst(self,player.position-Vector2(0,22),Color("#ff5167"),1.25)
	combo = 0
	if room==2 and not trial_clear and region.trial=="无伤": _fail("丝线破损")

func _dead(foe: Node) -> void:
	enemies -= 1
	if foe.marked:
		seals = mini(needed,seals+1)
		player.heal(1)
		sound("pickup")
	if foe.boss:
		boss_won = true
		end_t = 1.5
		player.heal(99)
		for shot in get_tree().get_nodes_in_group("projectile"): shot.queue_free()
		for c in get_children():
			if c is Hazard: c.queue_free()
		eye.shake(5,0.25)
		completed.emit()
	if room==2 and enemies==0 and not trial_clear:
		if region.trial in ["净场","无伤"]: _win()
		elif region.trial=="连击": _fail("未达六连击")

func _win() -> void:
	if trial_clear or pending: return
	trial_clear = true
	running = false
	player.heal(99)
	sound("pickup")
	for c in get_children():
		if c is Foe or c is Hazard or c is ProjectileScript: c.queue_free()
	notice("取得记忆绣片    ·    从任一端返回",3)
	challenge_won.emit()

const ProjectileScript := preload("res://src/enemies/projectile.gd")

func sound(id: String,volume := 0.0) -> void:
	if audio: audio.play_sfx(id,volume)

func notice(text: String,seconds := 1.8) -> void:
	message.emit(text,seconds)

func _fail(reason: String) -> void:
	if pending: return
	pending = true
	failed.emit(reason)

func _physics_process(delta: float) -> void:
	if pending: return
	time += delta
	end_t = maxf(0,end_t-delta)
	if player.get_hearts()<=0:
		_fail("断线")
		return
	if room==2 and not trial_clear:
		if player.position.x>100 or player.is_attacking(): running = true
		if running:
			elapsed += delta
			gap -= delta
			if gap<=0: combo = 0
			if region.trial=="守望" and elapsed>=wave*4.5:
				_spawn(wave%3,clampi(int(player.position.x/88)+(2 if player.position.x<width/2.0 else -2),1,pattern.length()-2))
				wave += 1
			if elapsed>=trial_limit:
				if region.trial=="守望": _win()
				else: _fail("时间耗尽")
	for p in knots:
		if (player.position-Vector2(0,20)).distance_to(p)<37:
			seals += 1
			knots.erase(p)
			player.heal(1)
			sound("pickup")
			Sparks.burst(self,p,light)
			break
	if room==1: _take_lanterns()
	_latch()
	if not get_tree().paused: _check_portals(delta)
	_update_goal()
	queue_redraw()

func _check_portals(delta: float) -> void:
	if wait_end_release:
		if Input.get_axis("move_left","move_right")>0.1 and player.position.x>width-70: return
		wait_end_release = false
	if time<0.42 or end_t>0 or pending: return
	for i in exits.size():
		var door: Dictionary = exits[i]
		var at: Vector2 = door.at
		var dist := player.position-at
		if i==arrival_lock:
			if absf(dist.x)>37 or absf(dist.y)>36: arrival_lock = -1
			else: continue
		var side := str(door.slot)
		var near := absf(dist.x)<21 and absf(dist.y)<10 and player.is_on_floor()
		if not door.branch:
			near = absf(dist.y)<48 and (dist.x<18 if side=="west" else dist.x>-18)
		if not near: continue
		if door.branch:
			if absf(player.velocity.x)>18: continue
			travel_t += delta
			if travel_t<0.64: return
		else:
			var axis := Input.get_axis("move_left","move_right")
			if (side=="west" and axis>=-0.1) or (side=="east" and axis<=0.1): continue
		if room==2 and side=="east" and region.trial=="疾行" and not trial_clear:
			_win()
			if get_tree().paused: return
		if not gate_open(door):
			if time-last_notice>1.8:
				notice("尚未解开    ·    "+gate_hint(door))
				last_notice = time
			continue
		pending = true
		travel.emit(door.zone,door.room,door.entry)
		return
	travel_t = 0

func gate_hint(door: Dictionary) -> String:
	match str(door.gate):
		"region": return "先解开目标章节"
		"won","boss": return "先击败本章首领"
		"ribbon_seals": return "需本章绣片、金印"
		"trial": return "先完成本章试炼"
	return goal

func _update_goal() -> void:
	match room:
		0: goal = "拾取丝结 %d / 2" % seals if seals<2 else "前往"+str(region.rooms[1])
		1: goal = "破除金印 %d / 2" % seals if seals<2 else "前往"+str(region.rooms[3])
		2:
			var rule: String = {"疾行":"抵达右门","净场":"全灭敌人","守望":"坚持生存","无伤":"无伤清场","连击":"连击 %d / 6"%combo}[region.trial]
			goal = "绣片已得" if trial_clear else "%s   %02d 秒" % [rule,ceili(trial_limit-elapsed)]
		3: goal = "走向晨光" if boss_won else "击败"+str(region.boss)

func _draw() -> void:
	var v := Village.by_zone(zone)
	var vx := Village.sign_x(zone,room)
	if vx>=0:
		var at := Vector2(vx,ground(vx))
		draw_rect(Rect2(at-Vector2(2,34),Vector2(4,34)),Color("#785951"))
		draw_rect(Rect2(at-Vector2(24,43),Vector2(48,15)),Color("#242438"))
		draw_rect(Rect2(at-Vector2(24,43),Vector2(48,15)),Color("#d7ae83"),false,1)
		draw_string(FontKit.get_font(),at-Vector2(24,32),v.name,HORIZONTAL_ALIGNMENT_CENTER,48,10,Color("#ffe0b4"))
	for i in range(1,high_route.size()):
		var a := high_route[i-1]-Vector2(0,3)
		var b := high_route[i]-Vector2(0,3)
		draw_dashed_line(a,b,Color(light,0.46),1,3)
	for pos in lanterns:
		var p := pos+Vector2(roundf(2*sin(time*3)),0)
		draw_line(p+Vector2(0,-26),p,Color("#ffe7ac"))
		for i in 5: draw_circle(p,18-i*3,Color(1.0,0.72,0.23,0.1))
		draw_rect(Rect2(p-Vector2(6,8),Vector2(12,16)),Color("#633359"))
		draw_rect(Rect2(p-Vector2(5,6),Vector2(10,12)),Color("#ff9948"))
		draw_rect(Rect2(p-Vector2(3,6),Vector2(6,12)),Color("#ffe78a"))
		draw_rect(Rect2(p-Vector2(1,3),Vector2(2,6)),Color.WHITE)
		draw_line(p+Vector2(0,7),p+Vector2(0,13),Color("#ffc047"),2)
	for p in knots:
		var c := p+Vector2(0,roundf(3*sin(time*4)))
		for i in 5:
			draw_circle(c,17-i*3,Color(light,0.085))
		draw_polyline(PackedVector2Array([c+Vector2(0,-8),c+Vector2(5,0),c+Vector2(0,8),c-Vector2(5,0),c+Vector2(0,-8)]),Color("#fff4ae"),2)
		draw_circle(c,2,Color.WHITE)
	for d in exits:
		var at: Vector2 = d.at
		var locked: bool = not gate_open(d) and not (room==2 and d.slot=="east" and region.trial=="疾行")
		if room==3 and not boss_won and at.x<60: continue
		var col := Color("#ffc689") if d.branch else Color("#f38995") if locked else light
		draw_rect(Rect2(at-Vector2(16,36),Vector2(32,36)),Color(dark,0.89))
		for side in [-1,1]:
			var base := at+Vector2(16*side,0)
			draw_line(base,base-Vector2(0,36),col,2)
			draw_line(base-Vector2(0,36),at-Vector2(0,51),col,2)
		for i in 4:
			var r := 11+sin(time*2+i)*3
			draw_circle(at-Vector2(0,22),r,Color(col,0.1))
		if locked:
			draw_line(at-Vector2(13,32),at+Vector2(13,-8),col,2)
			draw_line(at-Vector2(13,8),at+Vector2(13,-32),col,2)
		if d.branch and travel_t>0:
			draw_arc(at-Vector2(0,24),12,-PI/2,TAU*travel_t/0.48-PI/2,32,Color.WHITE,2)
		draw_rect(Rect2(at-Vector2(31,68),Vector2(62,14)),Color(dark,0.9))
		draw_string(FontKit.get_font(),at-Vector2(31,57),d.label,HORIZONTAL_ALIGNMENT_CENTER,62,10,col)
