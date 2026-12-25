extends CharacterBody2D
## 绯蝶守廊人 • entrance, two-phase encounter and recovery windows are real simulation time.
## Positions passed to setup are local to the room, not the camera. Floor = arena.end.y.
signal died(foe: Node)
signal boss_died
signal phase_changed(value: int)
signal skill_started(move: String)
signal hp_changed(hp: int, maximum: int)
const DB = preload("res://src/crimson_chapel/choreography.gd")
const Ink = preload("res://src/crimson_chapel/chapel_ink.gd")
const Patterns = preload("res://src/crimson_chapel/chapel_patterns.gd")
const ArtBank = preload("res://src/crimson_chapel/chapel_art.gd")
enum State { DORMANT, INTRO, REST, CHAIN, TRANSFORM, DEFEATED }
const SPELLS = [
	[["sigil","pillarLeft","pillarRight"],["sigil","pillarLeft","pillarSplit"]],
	[["bank","knifeSeq","knifePair"],["bank","knifeSeq","knifeAll"]],
	[["sigil","starLine","starOffset"],["sigil","starLine","starSides"]],
	[["mirrorWarn","mirrorHigh","mirrorLow"],["mirrorWarn","mirrorHigh","mirrorSplit"]],
	[["focus","pillarSplit","moonLow"],["focus","pillarSplit","moonDouble"]]]
const P1_NAMES = ["蝶印·落帘柱阵","背印·血刃扇","廊底·血星落点","镜帘·交错折束","末式·蝶灯血月"]
const P1_POSES = {"sigil":[1,2,3],"bank":[6,7,9],"knife":[5,7,10],"pillar":[1,2,3],"star":[3,4,5],"mirrorpre":[6,7,8],"mirror":[8,9,10],"moon":[8,9,11],"none":[0,0,11]}
const ORDER = [0,7,12,1,8,2,13,9,3,10,4,14,5,11,6]
const TRANSFORM_TIMES = [0.0,.3,.62,.94,1.25,1.57,1.87,2.18,2.55,2.92,3.35,3.78,4.13,4.56,5.02,5.52]
const WARM := Color("#ffb59b")
var title := "绯蝶守廊人"
var boss := true
var hp := 80
var max_hp := 80
var phase := 1
var state := State.DORMANT
var player: Node2D
var arena := Rect2(0,0,480,218)
var art: Sprite2D
var ink: Node2D
var textures := {}
var collider: CollisionShape2D
var clock := 0.0
var elapsed := 0.0
var family := 0
var choice := 0
var cycle := 0
var route: Array = []
var step := 0
var move := ""
var frame := 0
var facing := -1
var previous_frame := 0
var step_origin := Vector2.ZERO
var locked := {}
var hits := {}
var damage_shapes: Array = []
var struck_flash := 0.0
var walk_dir := -1
var cue_played := false
var audio: AudioStreamPlayer
var previous_intro_cue := -1
var title_group := ""
var suffered := false

func _ready() -> void:
	collision_layer = 0
	collision_mask = 0
	z_index = 4
	add_to_group("enemy")
	add_to_group("hurtable")
	art = Sprite2D.new()
	art.name = "Actor"
	art.centered = false
	art.region_enabled = true
	art.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	add_child(art)
	for id in ["entry","casting","eclipse","combat"]: textures[id] = ArtBank.texture(id)
	collider = CollisionShape2D.new()
	collider.name = "CollisionShape2D"
	var box := RectangleShape2D.new()
	box.size = Vector2(24,54)
	collider.shape = box
	collider.position.y = -27
	add_child(collider)
	ink = Ink.new()
	ink.name = "PixelFX"
	add_child(ink)
	audio = AudioStreamPlayer.new()
	audio.volume_db = -12
	if AudioServer.get_bus_index("SFX") >= 0: audio.bus = "SFX"
	add_child(audio)
	art.hide()

func setup(who: Node2D, interior: Rect2, entrance := true) -> void:
	player = who
	arena = interior
	position = room_point(317,218)
	hp = max_hp
	phase = 1
	cycle = 0
	elapsed = 0
	clock = 0
	previous_intro_cue = -1
	locked.clear()
	hits.clear()
	art.show()
	state = State.INTRO if entrance else State.REST
	collision_layer = 0 if entrance else 4
	pose("entry",15 if not entrance else 0)
	ink.position = -position
	ink.start_frame()
	ink.finish_frame()

func room_point(x: float, y: float) -> Vector2:
	return Vector2(arena.position.x + x*arena.size.x/480.0,arena.end.y + y - 218.0)

func target_at() -> Vector2:
	return (get_parent() as Node2D).to_local(player.global_position)

func pose(sheet: String, idx: int) -> void:
	frame = idx
	var wide := sheet == "combat"
	var w := 128 if wide else 100
	var h := 112 if wide else 100
	var cols := 8 if wide else 4
	art.texture = textures[sheet]
	art.region_rect = Rect2((idx%cols)*w, floori(float(idx)/cols)*h,w,h)
	art.offset = Vector2(-w/2.0,-98)
	# Phase I cast faces right; the authored entry, eclipse and 48-frame banks face left.
	art.scale.x = facing if sheet == "casting" else -facing
	art.modulate = Color(1.45,1.15,1.15) if struck_flash>0 else Color.WHITE

func _physics_process(dt: float) -> void:
	if not is_instance_valid(player) or state in [State.DORMANT,State.DEFEATED]: return
	elapsed += dt
	clock += dt
	struck_flash = maxf(0,struck_flash-dt)
	ink.start_frame()
	damage_shapes.clear()
	match state:
		State.INTRO: play_intro()
		State.TRANSFORM: play_transform()
		State.REST:
			var target := target_at()
			facing = -1 if target.x < position.x else 1
			if phase == 2:
				var dx := target.x-position.x
				if absf(dx)>52: position.x += signf(dx)*minf(absf(dx)-52,dt*90.0)
				position.x = clampf(position.x,arena.position.x+23,arena.end.x-23)
				pose("combat",28 if absf(dx)<60 else (16+int(elapsed*7)%4))
			else: pose("casting",0)
			if clock >= (.77 if phase==2 else .95): choose_route()
		State.CHAIN: play_step()
	if phase == 2 and state != State.TRANSFORM: halo(1.0)
	ink.position = -position
	ink.finish_frame()

func play_intro() -> void:
	const SOUNDS = [[1.72,"heavy_armor/boss_land"],[2.12,"thread/foe_draw"],[2.83,"thread/foe_weight"],[3.74,"thread/foot"],[5.93,"thread/foe_chime"],[7.21,"heavy_armor/boss_tell"]]
	for i in SOUNDS.size():
		if clock >= float(SOUNDS[i][0]) and i > previous_intro_cue:
			sound(SOUNDS[i][1]); previous_intro_cue = i
	art.visible = clock >= 2.68
	position.x = lerpf(room_point(355,218).x,room_point(317,218).x,smoothstep(2.8,6.15,clock))
	if clock>=2.02 and clock<5.85: ink.stamp("portal",room_point(355,218),(clock-2.02)/3.8,1.0,0,.9,true)
	pose("entry",lookup_frame(DB.ENTRY,clock))
	if clock>=8.8: rest()

func play_transform() -> void:
	pose("eclipse",lookup_frame(TRANSFORM_TIMES,clock))
	if clock >= 3.78:
		halo(smoothstep(3.78,4.8,clock))
		if not cue_played: sound("thread/foe_chime"); cue_played=true
	if clock>=7.0: rest()

func halo(strength: float) -> void:
	var pulse := 0.82 + 0.12*sin(elapsed*2.4)
	ink.stamp("back",position+Vector2(-facing*9,-50),minf(.999,strength),1.0,0,pulse*(.25+.65*strength),true)

func lookup_frame(times: Array, when: float) -> int:
	var idx := 0
	for i in times.size():
		if when >= float(times[i]): idx = i
	return idx

func rest() -> void:
	state = State.REST
	clock = 0.0
	position.y = arena.end.y
	art.show()
	collision_layer = 4
	route.clear()
	locked.clear()
	hits.clear()

func choose_route() -> void:
	var g := cycle % 5 if phase==1 else int(ORDER[cycle%15])
	var variant := int(cycle/5.0)%2 if phase==1 else (int(cycle/15.0)+g)%2
	cycle += 1
	start_route(g,variant)

func start_route(g: int, variant: int) -> void:
	family = clampi(g,0,4 if phase==1 else 14)
	choice = clampi(variant,0,1)
	title_group = P1_NAMES[family] if phase==1 else str(DB.ROUTES[family].title)
	route = SPELLS[family][choice].duplicate() if phase==1 else DB.ROUTES[family].branches[choice].duplicate()
	state = State.CHAIN
	step = 0
	begin_step()

func begin_step() -> void:
	previous_frame = frame
	clock = 0.0
	move = str(route[step])
	step_origin = position
	facing = -1 if target_at().x<position.x else 1
	walk_dir = facing
	locked.clear()
	hits.clear()
	cue_played=false
	skill_started.emit(move)
	if move in ["bank","draw","sigil","mirrorWarn"]: sound("thread/foe_draw")

func play_step() -> void:
	var m: Array=DB.MOVES[move]
	var pre:=float(m[1]); var act:=float(m[2]); var post:=float(m[3])
	var u:=clampf((clock-pre)/act,0,1)
	var kind:=str(m[5])
	if phase==2:
		var travel:float = -float(m[9]) if m.size()>9 else 0.0
		position.x=clampf(step_origin.x + walk_dir*travel*smoothstep(0,1,u),arena.position.x+20,arena.end.x-20)
		position.y=arena.end.y - (41*sin(PI*clampf((clock-.08)/.55,0,1)) if move=="aircut" else 0.0)
		var frames:Array=DB.SETS[move]
		var id:int = frames[0 if clock<pre*.61 else 1 if clock<pre else 1 if u<.2 else 2 if u<.76 else 3]
		if move=="draw": id=0 if clock<.10 else 1 if clock<.14 else 2 if clock<.24 else 3
		elif move=="recover" and previous_frame>=32: id=47
		elif step>0 and clock<.045: id=previous_frame
		pose("combat",id)
	else:
		var frames:Array=P1_POSES.get(kind,[0,3,11])
		pose("casting",int(frames[0 if clock<pre else 1 if clock<=pre+act else 2]))
	if clock>=pre and not cue_played:
		cue_played=true
		if kind in ["pillar","crack","star","burst"]: sound("thread/foe_ground")
		elif kind in ["slash","reverse","air","thrust","knife","mirror","moon"]: sound("thread/foe_draw")
	Patterns.paint(self,m,clock-pre,u)
	if clock>=pre+act+post:
		step+=1
		if step>=route.size(): rest()
		else: begin_step()

func blade_axis(id: int) -> Array:
	if id<0 or id>=32: return []
	var coords:Array = DB.AXES[id]
	var result: Array[Vector2]=[]
	for point in coords: result.append(position+Vector2((float(point[0])-64.0)*-facing,float(point[1])-98))
	return result

func strike(a: Vector2, b: Vector2, radius: float, tag: int) -> void:
	damage_shapes.append([a,b,radius])
	if hits.has(tag): return
	# Same visible axis as the stamp. Use a vertical capsule inset in the player's 24x40 body,
	# not a room-sized Area or a hit against the whole sprite bounding box.
	var pos := target_at()
	var foot := pos+Vector2(0,-8); var head := pos+Vector2(0,-32)
	var near := Geometry2D.get_closest_points_between_segments(a,b,head,foot)
	var d:float = near[0].distance_to(near[1]) if a.distance_squared_to(b)>.0001 else Geometry2D.get_closest_point_to_segment(a,head,foot).distance_to(a)
	if d <= radius+7:
		hits[tag]=true
		if player.has_method("take_damage"): player.take_damage(1,global_position.x)

func take_hit(amount: int, _from_x: float) -> void:
	if amount<=0 or state not in [State.CHAIN,State.REST]: return
	var value:=amount
	if phase==2 and move=="guard" and state==State.CHAIN and clock<.5: value=maxi(1,ceili(amount*.42))
	hp=maxi(0,hp-value)
	struck_flash=.09
	if phase==1 and hp<=max_hp/2:
		hp=maxi(1,hp); phase=2; state=State.TRANSFORM; clock=0; cycle=0; cue_played=false
		position.y=arena.end.y
		collision_layer=0
		route.clear(); locked.clear(); hits.clear(); damage_shapes.clear()
		ink.start_frame();ink.finish_frame()
		phase_changed.emit(phase)
		sound("thread/foe_weight")
	elif hp<=0:
		state=State.DEFEATED
		collision_layer=0
		ink.start_frame();ink.finish_frame()
		sound("thread/foe_chime")
		hp_changed.emit(hp,max_hp)
		died.emit(self)
		boss_died.emit()
		queue_free()
		return
	hp_changed.emit(hp,max_hp)

func sound(id: String) -> void:
	if not is_instance_valid(audio): return
	var path:="res://assets/audio/"+id+".wav"
	if ResourceLoader.exists(path):
		audio.stream = load(path)
		audio.play()
