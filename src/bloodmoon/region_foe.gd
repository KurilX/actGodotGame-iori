extends CharacterBody2D
## Encounters use world-anchored attack patterns. Each attack locks its target at
## the tell, renders the real future collision paths, and cannot hurt in recovery.
signal died(foe: Node)
signal told(kind_id: String)
signal module_started(kind_id: String, module_id: StringName)
enum Beat { ROAM, TELL, RELEASE, RECOVER, STAGGER, GONE }
const ART := "res://art/bloodmoon/vespers.png"
const HIGH_ART := "res://art/bloodmoon/high.png"
const CELL := Vector2i(76,56)
const HOT := Color("#e76d82")
const GOLD := Color("#ffdc9d")
const COLD := Color("#80d6d7")
const PLUM := Color("#49273f")
# id -> Chinese display name, HP, sheet row, range, cyclic set of active modules.
const INFO := {
	"sexton":["覆钟役",8,0,172,["toll","handbell","afterbell"]],
	"moth":["彩窗蛾",4,1,170,["glass_dive","fan","skipper"]],
	"censer":["提炉司祷",7,2,190,["censer_pair","smoke_arch","cinder_orbit","vesper_retreat"]],
	"gargoyle":["滴水石像鬼",10,0,168,["stone_drop","wingcharge","stone_chips","vault"]],
	"lodestar":["玫窗星仪",10,1,170,["lattice","opening_v","shutter","orbits","inner_ring"]],
	"lamplighter":["引灯灵猫",8,2,180,["lamp_retreat","lantern_lob","skipfire","false_wick","lamp_sweep"]]
}
# Real duration in seconds. A previous move fully recovers before another starts.
const TIMES := {
	"toll":[.82,.90,.76], "handbell":[.60,.36,.90], "afterbell":[.96,1.1,.92],
	"glass_dive":[.74,.47,.86], "fan":[.63,.65,.69], "skipper":[.78,.65,.94],
	"censer_pair":[.90,1.2,1.0],"smoke_arch":[.77,.82,.79],"cinder_orbit":[.83,1.05,.93],"vesper_retreat":[.76,.94,.82],
	"stone_drop":[.82,.70,1.05],"wingcharge":[.62,.49,.92],"stone_chips":[.84,.72,.79],"vault":[.72,.68,.95],
	"lattice":[1.0,.59,1.04],"opening_v":[.83,.60,.89],"shutter":[.97,.82,1.06],"orbits":[.81,.89,.92],"inner_ring":[.83,.75,.92],
	"lamp_retreat":[.72,1.02,.94],"lantern_lob":[.76,1.06,.94],"skipfire":[.78,.80,.91],"false_wick":[.90,.85,.97],"lamp_sweep":[.80,.65,.93]
}
const FLYING := ["moth","gargoyle","lodestar"]
var kind: String
var title: String
var hp := 1
var max_hp := 1
var phase := 1
var boss := false
var hit_height := 36.0
var home := Vector2.ZERO
var bounds := Rect2()
var player: CharacterBody2D
var mode := Beat.ROAM
var t := 0.0
var age := 0.0
var cooldown := .52
var facing := 1
var flash := 0.0
var origin := Vector2.ZERO
var lock_point := Vector2.ZERO
var aim := Vector2.ZERO
var flight := Vector2.ZERO
var active := false
var attack_id := 0
var impacts := 0
var cycle := 0
var last_cast := {}
var move_id: String = ""
var body: Sprite2D
var shape: CollisionShape2D
var _info: Array
var _timing: Array
var _target_body: CollisionShape2D
var _audio: Node
var _spent := false
var _stopped := false
var _ground_stopped := {}
var _land_y := 0.0
static var _textures := {}

func _ready() -> void:
	collision_layer = 4
	collision_mask = 1
	z_index = 4
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	add_to_group("hurtable")
	add_to_group("enemy")
	shape = CollisionShape2D.new()
	shape.name = "CollisionShape2D"
	shape.shape = RectangleShape2D.new()
	add_child(shape)
	body = Sprite2D.new()
	body.region_enabled = true
	body.region_filter_clip_enabled = true
	add_child(body)
	set_physics_process(false)

func setup(kind_id: String, target: CharacterBody2D, base: Vector2, limits: Rect2) -> void:
	assert(INFO.has(kind_id))
	kind = kind_id
	_info = INFO[kind]
	title = str(_info[0])
	player = target
	_target_body = player.get_node_or_null("CollisionShape2D")
	_audio = get_tree().root.find_child("AudioMgr", true, false)
	home = base; bounds = limits.abs()
	var art := HIGH_ART if kind in ["gargoyle","lodestar","lamplighter"] else ART
	if not _textures.has(art):
		if ResourceLoader.exists(art):
			_textures[art] = load(art)
		else:
			# Source-only checkout before editor import. Exports use the native
			# compressed resource above, not a filesystem path.
			var image := Image.load_from_file(art)
			if image and not image.is_empty(): _textures[art] = ImageTexture.create_from_image(image)
	body.texture = _textures[art]
	position = _perch()
	max_hp = int(_info[1]); hp = max_hp
	var box := shape.shape as RectangleShape2D
	box.size = Vector2(21,17) if kind=="moth" else Vector2(30,32) if kind=="gargoyle" else Vector2(26,24) if kind=="lodestar" else Vector2(23,35)
	hit_height = box.size.y
	shape.position.y = 0 if kind in FLYING else -hit_height/2
	mode=Beat.ROAM; t=0.0; facing=1
	_pose()
	set_physics_process(true)

func _perch() -> Vector2:
	return home - Vector2(0,70 if kind=="gargoyle" else 52 if kind in FLYING else 0)

func _local_player() -> Vector2:
	return get_parent().to_local(player.global_position)

func _hurt_rect() -> Rect2:
	if is_instance_valid(_target_body) and _target_body.shape is RectangleShape2D:
		var sb := _target_body.shape as RectangleShape2D
		return Rect2(get_parent().to_local(_target_body.global_position)-sb.size*.5,sb.size)
	return Rect2(_local_player()-Vector2(10,38), Vector2(20,38))

func _bound_x(x: float) -> float:
	return clampf(x,bounds.position.x+10,bounds.end.x-10)

func _cue(key: String) -> void:
	if is_instance_valid(_audio) and _audio.has_method("play_sfx") and _local_player().distance_to(position)<240:
		_audio.play_sfx(key,-6)

func _physics_process(dt: float) -> void:
	advance(dt)

func advance(dt: float) -> void:
	if kind=="": return
	t+=dt; age+=dt; flash=maxf(0.,flash-dt)
	if mode==Beat.GONE:
		body.modulate.a=clampf(1.-t/.19,0,1)
		if t>.20 and not is_queued_for_deletion(): queue_free()
		queue_redraw(); return
	if not is_instance_valid(player): return
	var dx:=_local_player().x-position.x
	match mode:
		Beat.ROAM:
			active=absf(dx)<float(_info[3])+30 and absf(_local_player().y-home.y)<84
			cooldown=maxf(0,cooldown-dt)
			var perch:=_perch()
			if kind in ["moth","lodestar"]:perch+=Vector2(sin(age)*8,sin(age*1.85)*4)
			if kind in FLYING or position.distance_to(home)>2:_move_checked(perch,dt*72)
			if active:
				facing=1 if dx>=0 else -1
				if cooldown<=0 and absf(dx)<=float(_info[3]) and not _ray(position+shape.position,_hurt_rect().get_center()):
					var choice:=_choose_move()
					last_cast[choice]=cycle
					_begin(choice)
					cycle+=1
		Beat.TELL:
			if move_id=="stone_drop":
				var per:=Vector2(lock_point.x,home.y-72)
				_move_checked(per,dt*340)
			if t>=float(_timing[0]):
				mode=Beat.RELEASE; t=0.
				_cue("foe_chime" if kind in ["lodestar","moth"] else "foe_ground")
		Beat.RELEASE:
			var u:=clampf(t/float(_timing[1]),0,1)
			_actor_motion(u)
			if not _spent:
				for item:Array in geometry(u,false):
					if _touches(item):
						_spent=true; impacts+=1
						if player.has_method("take_damage"):player.take_damage(1,global_position.x)
						break
			if t>=float(_timing[1]):
				mode=Beat.RECOVER;t=0.
		Beat.RECOVER,Beat.STAGGER:
			var duration:=.32 if mode==Beat.STAGGER else float(_timing[2])
			if kind in FLYING or position.distance_to(home)>2: _move_checked(_perch(),dt*(118 if kind in FLYING else 65))
			if t>=duration:
				mode=Beat.ROAM;t=0.;cooldown=.27
	_pose();queue_redraw()

# Score from information the AI is allowed to know now, never from future input.
# No roll/per-frame RNG: repeat penalty and a gradual age bonus prevent camping
# a favourite move forever while always keeping attack choices learnable.
func _choose_move() -> String:
	var list:Array=_info[4]
	var p:=_local_player()
	var gap:=absf(p.x-position.x)
	var high:bool=p.y<home.y-29
	var pressed:=gap<46.0
	var injured:=hp*2<max_hp
	var pref:={}
	match kind:
		"sexton":
			pref={"handbell":2.5 if pressed else .3,"toll":2.4 if gap>74 and not high else .5,"afterbell":1.9 if injured or high else .7}
		"moth":
			pref={"glass_dive":2.6 if gap>65 and not high else .6,"fan":2.6 if high else .8,"skipper":2.7 if pressed else .7}
		"censer":
			pref={"censer_pair":2.7 if gap>92 and not high else .7,"smoke_arch":2.4 if high else .9,"cinder_orbit":2.7 if pressed else .4,"vesper_retreat":3.1 if pressed and injured else .8}
		"gargoyle":
			pref={"stone_drop":2.7 if gap<53 and not high else .7,"wingcharge":2.9 if gap>100 else .6,"stone_chips":3.0 if high else .7,"vault":2.4 if gap>=53 and gap<=100 else .8}
		"lodestar":
			pref={"lattice":2.9 if gap>112 else .5,"opening_v":2.8 if high else .6,"shutter":2.5 if gap>48 and gap<=110 else .8,"orbits":3.1 if pressed else .7,"inner_ring":3.4 if injured and gap<=65 else .6}
		"lamplighter":
			pref={"lamp_retreat":3.1 if pressed else .4,"lantern_lob":2.9 if gap>108 and not high else .7,"skipfire":2.8 if gap>60 and not high else .7,"false_wick":3.6 if injured else .7,"lamp_sweep":3.3 if high and gap<=74 else .8}
	var high_score:=-INF
	var selected:String=str(list[0])
	for e:String in list:
		var wait:=cycle-int(last_cast.get(e,-1))
		var score:=float(pref.get(e,0.0))+float(mini(8,wait))*.67
		if last_cast.has(e) and wait<=1:score-=3.
		if score>high_score:high_score=score;selected=e
	return selected

func _begin(id: String) -> void:
	assert(TIMES.has(id))
	move_id=id; _timing=TIMES[id]
	origin=position
	var p:=_local_player()
	facing=1 if p.x>=position.x else -1
	var cx:=_bound_x(p.x)
	lock_point=Vector2(cx,home.y-5)
	aim=_hurt_rect().get_center()
	aim.x=_bound_x(aim.x)
	aim.y=clampf(aim.y,bounds.position.y+8,home.y-7)
	flight=Vector2(_bound_x(origin.x-facing*39),origin.y)
	_spent=false; _stopped=false; _ground_stopped.clear()
	t=0.;mode=Beat.TELL
	attack_id+=1; told.emit(kind);module_started.emit(kind,id)
	_cue("foe_chime" if kind in ["lodestar","censer"] else "foe_draw")

func _ray(a: Vector2,b: Vector2) -> bool:
	if a.distance_squared_to(b)<.02 or not is_inside_tree():return false
	var room:Node2D=get_parent()
	var q:=PhysicsRayQueryParameters2D.create(room.to_global(a),room.to_global(b),1)
	return not get_world_2d().direct_space_state.intersect_ray(q).is_empty()

func _move_checked(dest: Vector2, dist: float) -> void:
	var next:=position.move_toward(dest,dist)
	var off:=Vector2(0,0 if kind in FLYING else -13)
	if not _ray(position+off,next+off):position=next
	elif mode==Beat.RELEASE:_stopped=true

func _planned(u: float) -> Vector2:
	var to_goal:=Vector2(_bound_x(aim.x),aim.y)
	match move_id:
		"glass_dive":
			return origin.lerp(to_goal,clampf(u*1.35,0,1))
		"skipper":
			var pivot:=Vector2(_bound_x(origin.x-facing*15),origin.y-12)
			return origin.lerp(pivot,u/.28) if u<.28 else pivot.lerp(to_goal,(u-.28)/.72)
		"stone_drop":
			return Vector2(lock_point.x,lerpf(home.y-72,home.y-20,clampf(u*1.7,0,1)))
		"wingcharge":
			return origin.lerp(Vector2(_bound_x(origin.x+facing*minf(104,absf(aim.x-origin.x)+12)),home.y-24),clampf(u*1.3,0,1))
		"vault":
			return Vector2(lerpf(origin.x,aim.x,u),lerpf(origin.y,home.y-19,u)-34*sin(u*PI))
		"vesper_retreat","lamp_retreat":
			return origin.lerp(flight,clampf(u*2.7,0,1))
	return origin

func _actor_motion(u: float) -> void:
	if _stopped:return
	if move_id in ["glass_dive","skipper","stone_drop","wingcharge","vault","vesper_retreat","lamp_retreat"]:
		var desired:=_planned(u)
		if not (kind in FLYING) and not _ray(desired-Vector2(0,4),desired+Vector2(0,9)):
			_stopped=true;return
		_move_checked(desired,999)

# Geometry tuples: [type, point A, point B or ZERO, radius]. Same source for
# damage and pixels. This also lets tests inspect gaps without inventing targets.
func orb(p:Vector2,r:float)->Array:return ["orb",p,Vector2.ZERO,r]
func beam(a:Vector2,b:Vector2,r:float)->Array:return ["beam",a,b,r]
func ring(p:Vector2,r:float)->Array:return ["ring",p,Vector2.ZERO,r]
func _point(vx:float,vy:float)->Vector2:return Vector2(_bound_x(vx),vy)
func _lob(a:Vector2,b:Vector2,u:float,h:float)->Vector2:return a.lerp(b,u)-Vector2(0,h*4*u*(1-u))
func _ground_wave(rows:Array,o:Vector2,dir:float,u:float,length:float,preview:bool,index:int)->void:
	var p:=_point(o.x+dir*u*length,o.y)
	if preview:
		rows.append(orb(p,4));return
	if _ground_stopped.has(index):return
	# Use small probes along the traveled segment, so long frames do not tunnel
	# a narrow ledge. Stop forever on the first drop; never reappear beyond it.
	var pieces:=maxi(1,ceili(absf(p.x-o.x)/7))
	var prev:=o
	for i in range(1,pieces+1):
		var a:=o.lerp(p,float(i)/pieces)
		if not _ray(a-Vector2(0,2),a+Vector2(0,10)) or _ray(prev,a):
			_ground_stopped[index]=true;return
		prev=a
	rows.append(orb(p,5))

func geometry(u:float,preview:bool)->Array:
	var rows:Array=[]
	var ground:=Vector2(origin.x,home.y-5)
	var muzzle:=origin+Vector2(12*facing,-24)
	var centre:=_point(aim.x,home.y-23)
	var g:=lock_point
	match move_id:
		"toll":_ground_wave(rows,ground,facing,u,155,preview,0)
		"afterbell":
			_ground_wave(rows,ground,facing,minf(1,u*1.3),143,preview,0)
			if u>.38:_ground_wave(rows,ground,-facing,(u-.38)/.62,99,preview,1)
		"handbell":
			if u>.18 and u<.78:rows.append(ring(muzzle,lerpf(7,38,(u-.18)/.6)))
		"glass_dive","wingcharge","skipper","vault","stone_drop":
			if not preview and _stopped:return []
			rows.append(orb(_planned(u) if preview else position,8 if kind=="moth" else 12))
			if move_id=="stone_drop" and u>.64:rows.append(ring(g,6+23*(u-.64)/.36))
		"fan","stone_chips":
			var n:=3 if move_id=="fan" else 4
			for i in n:
				var v:Vector2=(aim-origin).normalized().rotated((i-(n-1)*.5)*.33)
				rows.append(orb(origin+v*u*(133 if n==3 else 112)+Vector2(0,25*u*u if n==4 else 0),4))
		"censer_pair","lantern_lob":
			var count:=2 if move_id=="censer_pair" else 1
			for i in count:
				var k:=u-i*.23
				if k<0 or k>.94:continue
				var tar:=_point(g.x+(i-.5)*30*facing if count==2 else g.x,g.y)
				rows.append(orb(_lob(muzzle,tar,clampf(k/.55,0,1),31),7 if k>=.55 else 4))
		"smoke_arch":
			# An ink crescent travels chest-high; its hollow centre is not a hit.
			var p:=muzzle.lerp(_point(g.x+facing*22,home.y-32),u)-Vector2(0,15*sin(u*PI))
			rows.append(ring(p,14))
		"cinder_orbit","orbits":
			var spin:=TAU*u
			var n:=3 if move_id=="orbits" else 2
			var mid:=origin if kind in FLYING else origin-Vector2(0,23)
			for i in n:rows.append(orb(mid+Vector2(cos(spin+i*TAU/n)*45,sin(spin+i*TAU/n)*18),5))
		"vesper_retreat","lamp_retreat":
			var n:=2 if move_id=="lamp_retreat" else 1
			for i in n:
				if u>.26+i*.25 and u<.88+i*.09:
					rows.append(orb(_point(ground.x-facing*(i*26+5),ground.y),8))
		"lattice":
			# Two short vertical strands frame a safe lane exactly where aim locked.
			for side in [-1,1]:
				var a:=_point(centre.x+side*35,home.y-76)
				rows.append(beam(a,a+Vector2(0,68),2))
		"opening_v":
			for side in [-1,1]:
				var a:=_point(centre.x+side*42,home.y-72)
				rows.append(beam(a,centre+Vector2(side*6,-2),2))
		"shutter":
			var angle:=lerpf(-1.20,.92,u)
			var v:=Vector2(cos(angle)*48,sin(angle)*32)
			rows.append(beam(centre-v,centre+v,2))
		"inner_ring":rows.append(ring(centre,lerpf(45,12,u)))
		"skipfire":
			for i in 3:
				var k:=u*1.20-i*.20
				if k<0 or k>1:continue
				var p:=ground+Vector2(facing*(9+111*k),-28*absf(sin(k*PI*2)))
				rows.append(orb(p,4))
		"false_wick":
			# A lamp's centre stays harmless; two flanking embers kindle in order.
			if u>.23 and u<.64:rows.append(orb(_point(g.x-facing*23,g.y),11))
			if u>.53 and u<.91:rows.append(orb(_point(g.x+facing*23,g.y),11))
		"lamp_sweep":
			var a:=muzzle
			var b:=a+Vector2(facing*cos(lerpf(-1.,.5,u))*52,sin(lerpf(-1.,.5,u))*31)
			rows.append(beam(a,b,3))
	return rows

func _touches(item:Array)->bool:
	var box:=_hurt_rect()
	var p:Vector2=item[1]
	var a:float=item[3]
	if item[0]=="orb":
		return p.distance_squared_to(p.clamp(box.position,box.end))<=a*a
	if item[0]=="beam":
		var b:Vector2=item[2]
		var outer:=box.grow(a)
		if outer.has_point(p) or outer.has_point(b):return true
		var corners:=[outer.position,Vector2(outer.end.x,outer.position.y),outer.end,Vector2(outer.position.x,outer.end.y)]
		for i in 4:
			if Geometry2D.segment_intersects_segment(p,b,corners[i],corners[(i+1)%4])!=null:return true
		return false
	var near:=p.distance_to(p.clamp(box.position,box.end))
	var far:=maxf(p.distance_to(box.position),p.distance_to(box.end))
	far=maxf(far,maxf(p.distance_to(Vector2(box.end.x,box.position.y)),p.distance_to(Vector2(box.position.x,box.end.y))))
	return near<=a+2 and far>=a-2

func take_hit(amount:int,_from_x:float)->void:
	if hp<=0 or amount<=0:return
	hp=maxi(0,hp-amount);flash=.12
	if hp==0:
		mode=Beat.GONE;t=0
		set_deferred("collision_layer",0);shape.set_deferred("disabled",true)
		remove_from_group("hurtable");remove_from_group("enemy")
		_cue("enemy_die");died.emit(self)
	elif amount>=4 or mode in [Beat.ROAM,Beat.RECOVER]:
		mode=Beat.STAGGER;t=0
	_pose();queue_redraw()

func _pose()->void:
	var col:=1 if mode==Beat.TELL else 2 if mode==Beat.RELEASE else 0
	body.region_rect=Rect2(col*CELL.x,int(_info[2])*CELL.y,CELL.x,CELL.y)
	body.flip_h=facing<0
	body.position=Vector2(0,1 if kind in FLYING else -26)
	if mode==Beat.ROAM:body.position.y+=roundf(sin(age*4)*.8)
	body.modulate=Color(1.45,1.3,1.2) if flash>0 else Color.WHITE

func _render(item:Array,preview:bool,colour:Color)->void:
	var p:Vector2=(item[1]-position).round()
	var r:float=item[3]
	var bc:=Color(colour,.70) if preview else colour
	match item[0]:
		"orb":
			if preview:draw_rect(Rect2(p,Vector2(2,2)),bc)
			else:
				draw_circle(p,r,PLUM)
				draw_circle(p,maxf(r-1.5,1.),colour)
				draw_rect(Rect2(p-Vector2.ONE,Vector2(2,2)),Color("#fff0bc"))
		"beam":
			var b:Vector2=(item[2]-position).round()
			if preview:
				for i in 8:draw_rect(Rect2(p.lerp(b,i/7.).round(),Vector2(2,1)),bc)
			else:
				draw_line(p,b,colour,r*2)
				draw_line(p,b,Color("#ffefd3"),1)
		"ring":
			draw_arc(p,r,PI*.05,TAU*1.02,20,bc,1 if preview else 3)

func _draw()->void:
	if kind=="":return
	var hue:=COLD if kind in ["moth","lodestar"] else HOT if kind in ["censer","lamplighter"] else GOLD
	if mode==Beat.TELL:
		var f:=clampf(t/float(_timing[0]),0,1)
		# Each six-dot trace / segment is geometry sampled in time, never a full-screen panel.
		for i in 6:
			for item:Array in geometry(float(i+1)/6.,true):
				_render(item,true,hue.darkened(.42*(1-f)))
	elif mode==Beat.RELEASE:
		for item:Array in geometry(clampf(t/float(_timing[1]),0,1),true if move_id in ["toll","afterbell"] else false):
			if move_id in ["toll","afterbell"]:
				var dir:=int(signf(item[1].x-origin.x))
				if _ground_stopped.has(1 if dir==-facing else 0):continue
				item[3]=5.
			_render(item,false,hue)
	elif mode==Beat.GONE:
		for i in 6:
			var p:=(Vector2.RIGHT.rotated(i*TAU/6)*t*70+Vector2(0,-16)).round()
			draw_rect(Rect2(p,Vector2(2,2)),Color(GOLD,1.-clampf(t/.19,0,1)))
	if mode!=Beat.GONE and hp<max_hp:
		var y:= -hit_height-7 if not kind in FLYING else -hit_height*.5-9
		draw_rect(Rect2(-12,y,24,2),PLUM);draw_rect(Rect2(-12,y,roundi(24.*hp/max_hp),2),HOT)
