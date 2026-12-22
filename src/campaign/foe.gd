extends CharacterBody2D
## A score is a string of actions. Each action locks its aim before impact.
## Chains can only switch phase during recovery, never in the middle of a tell.
const Book := preload("res://src/campaign/book.gd")
const Shot := preload("res://src/enemies/projectile.gd")
const Sparks := preload("res://src/campaign/sparks.gd")
enum Beat { STALK, TELL, STRIKE, REST, STUN }
signal died(foe: Node)
signal boss_died
signal skill_started(move: String)
const Signature := preload("res://src/campaign/signature.gd")
const LABEL := {"突":"穿阵","扫":"横斩","波":"地波","闪":"背袭","震":"裂地","种":"荆种","跃":"坠击","扇":"扇射","环":"星环","雨":"落雨","吸":"牵引"}
const SECOND := ["咬","追","扫","跃","扇","夹","刺","波","突","追","雨","闪"]
var level: Node2D
var player: CharacterBody2D
var region: Dictionary
var role: int
var zone: int
var title: String
var boss := false
var phase := 1
var _last_phase := 0
var hp := 1
var max_hp := 1
var body: Sprite2D
var glow: Color
var poses: Array[Texture2D] = []
var beat := Beat.STALK
var facing := -1
var timer := 0.0
var move := ""
var sequence := ""
var cycle := 0
var active := false
var flash := 0.0
var cooldown := 0.0
var frozen := 0.0
var target: Vector2
var wind := 0.0
var length := 0.0
var struck := false
var speed: float
var reach: float
var dash_len: float
var marked := false
var armor := 0
var break_cd := 0.0
var shift := false
var spawn_point := Vector2.ZERO
var time := 0.0
var hit_height := 20.0

func _ready() -> void:
	level = get_parent()
	player = level.player
	zone = level.zone
	region = Book.zone(zone)
	boss = role==3
	title = region.boss if boss else region.mobs[role]
	glow = Color(region.palette[0])
	spawn_point = position
	collision_layer = 4
	collision_mask = 1
	add_to_group("enemy")
	add_to_group("hurtable")
	body = Sprite2D.new()
	body.texture = Book.texture(zone,role)
	if boss:
		poses.append(body.texture)
		for i in 3: poses.append(load("res://art/thread/pose%d_%02d.png"%[i,zone]))
	else:
		poses.append(body.texture)
		for i in 2: poses.append(load("res://art/thread/m%dp%d_%02d.png"%[role,i,zone]))
	body.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	body.position.y = -body.texture.get_height()/2.0
	add_child(body)
	var shape := CollisionShape2D.new()
	var box := RectangleShape2D.new()
	hit_height = body.texture.get_height()*0.89
	box.size = Vector2([23,22,30,57][role],hit_height)
	shape.name = "CollisionShape2D"
	shape.shape = box
	shape.position.y = -hit_height*0.5
	add_child(shape)
	max_hp = int(region.hp) if boss else int([6,5,12][role])+int(zone*0.55)
	hp = max_hp
	speed = float([54,42,34,88][role])+zone*1.5
	if role==1: position.y -= 42
	z_index = 4 if boss else 3
	if boss: cooldown = 0.85

func take_hit(damage: int, from_x: float) -> void:
	if hp<=0: return
	active = true
	var braced := role==2 and beat==Beat.TELL and damage<4
	if boss and (shift or (beat==Beat.TELL and move=="绝")):
		damage = maxi(1,ceili(damage*0.48))
	hp = maxi(0,hp-(1 if braced else damage))
	flash = 0.115
	frozen = 0.052 if damage>=4 else 0.025
	if hp<=0:
		if level.eye.allow_shake: Sparks.burst(level,position-Vector2(0,hit_height/2),glow,1.55 if boss else .7)
		level.sound("enemy_die")
		died.emit(self)
		if boss: boss_died.emit()
		queue_free()
		return
	if boss:
		armor += damage
		if not shift and phase<3 and hp*3<=max_hp*(3-phase):
			shift = true
			timer = 0.22
			beat = Beat.REST
			sequence = ""
			cooldown = 0
			armor = 0
			velocity.x = signf(position.x-from_x)*156
		elif not shift and break_cd<=0 and armor>=28+zone and beat==Beat.TELL and move!="绝":
			break_cd = 4.4
			armor = 0
			beat = Beat.STUN
			timer = 0.67
			sequence = ""
			level.feedback.armor_break(self)
			level.notice("破势   ·   追击",0.65)
	elif not braced and (beat!=Beat.STRIKE or damage>=4):
		velocity.x += signf(position.x-from_x)*(75 if damage<4 else 124)
		beat = Beat.STUN
		timer = 0.14 if damage<4 else 0.32

func displace(skill: String, origin: float) -> void:
	if boss: return
	if skill=="挑月": velocity.y = -295
	if skill=="引线": velocity.x = signf(origin-position.x)*340

func _physics_process(dt: float) -> void:
	if not is_instance_valid(player) or hp<=0: return
	time += dt
	flash = maxf(0,flash-dt)
	var hit_tint := Color(1.45,1.21,1.06) if level.eye.allow_shake else Color(1.09,1.02,.93)
	body.modulate = hit_tint if flash>0 else Color(1.16,0.93,0.92) if beat==Beat.TELL else Color.WHITE
	if frozen>0:
		frozen -= dt
		return
	var dx := player.position.x-position.x
	if absf(dx)<(360 if boss else 202): active = true
	if not boss and absf(dx)>350: active = false
	timer -= dt
	cooldown -= dt
	break_cd = maxf(0,break_cd-dt)
	match beat:
		Beat.STALK:
			velocity.x = 0
			if active:
				facing = 1 if dx>=0 else -1
				var range_x := float([38,167,55,148][role])
				if not boss and region.ai[role] in ["突","闪","波","滚","雨","毒","跃","环"]: range_x = 129
				if absf(dx)>range_x and not shift:
					velocity.x = facing*speed
					if role==0 and zone in [0,3,6,10] and is_on_floor() and sin(time*8.0)>0.94:
						velocity.y = -168
					if is_on_wall() and is_on_floor(): velocity.y = -324
				elif cooldown<=0:
					_begin_chain()
				elif role==1 and absf(dx)<76:
					velocity.x = -facing*speed
		Beat.TELL:
			velocity.x = 0
			if move=="吸":
				player.velocity.x += signf(-dx)*1300*dt
			if timer<=0: _fire()
		Beat.STRIKE:
			_strike(dt)
		Beat.STUN,Beat.REST:
			velocity.x = move_toward(velocity.x,0,620*dt)
			if timer<=0:
				beat = Beat.STALK
				cooldown = 0.08 if boss else 0.40
	if role==1 and beat!=Beat.STRIKE:
		var altitude: float = level.ground(position.x,position.y+40)-40.0+sin(time*3.7)*12
		velocity.y = clampf((altitude-position.y)*4.0,-89,89)
	else:
		velocity.y = minf(500,velocity.y+1200*dt)
	move_and_slide()
	position.x = clampf(position.x,22,level.width-22)
	if position.y>level.terrain_bounds.end.y+55:
		position = spawn_point
	if boss:
		var frame := 1 if beat==Beat.TELL else 2 if beat==Beat.STRIKE else 3 if beat==Beat.STUN or (beat==Beat.REST and timer>0.45) else 0
		body.texture = poses[frame]
	else:
		var step := int(time*(8.0 if role==1 else 5.0))%2
		var frame := 1 if beat==Beat.TELL else 2 if beat==Beat.STRIKE else 0
		if beat==Beat.STALK and (role==1 or absf(velocity.x)>7): frame = step
		body.texture = poses[frame]
	body.flip_h = facing>0
	body.position.y = -body.texture.get_height()*0.5+roundf(sin(time*3.6)*1.3)
	body.position.x = -facing*4 if beat==Beat.TELL else facing*5 if beat==Beat.STRIKE else 0
	queue_redraw()

func _begin_chain() -> void:
	cycle += 1
	if boss:
		var next := 3 if hp*3<=max_hp else 2 if hp*3<=max_hp*2 else 1
		if next!=phase:
			phase = next
			shift = false
			break_cd = 2.35
			level.eye.shake(3,0.21)
			Sparks.burst(level,position-Vector2(0,46),glow,2.5)
		sequence = region.chains[phase-1]
		if cycle%2==0: sequence = sequence.substr(1)+sequence[0]
		if phase>=2 and cycle%3==0: sequence = "闪"+sequence
		if phase>1 and (phase==3 or cycle%2==0 or phase!=_last_phase):
			sequence = "绝"+sequence
		_last_phase = phase
	else:
		sequence = region.ai[role]
		if cycle%2==0 and role!=1: sequence = SECOND[zone]
		if role==2 and zone>=5: sequence += "扫"
	_next()

func _next() -> void:
	if sequence.is_empty():
		beat = Beat.REST
		timer = 1.02-0.10*phase if boss else 0.86
		return
	move = sequence[0]
	sequence = sequence.substr(1)
	beat = Beat.TELL
	target = player.position
	if boss and absf(target.x-position.x)>172 and move=="扫": move = "突"
	if move=="闪":
		Sparks.burst(level,position-Vector2(0,35),glow)
		position.x = clampf(target.x+signf(target.x-position.x)*(68 if boss else 36),36,level.width-36)
		position.y = level.ground(position.x,target.y)
	facing = 1 if target.x>=position.x else -1
	wind = (0.55-phase*0.055 if boss else 0.52)-zone*0.006
	if move in ["震","雨","吸","爆","跃"]: wind += 0.18
	if move=="绝":
		wind = 0.79
		level.notice(Signature.NAMES[zone]+"    ·    "+("终式" if phase==3 else "变招"),0.86)
	timer = wind
	reach = 86 if boss else 42
	if move=="夹": reach = 62
	if move in ["震","爆","刺"]: reach = 74 if boss else 48
	dash_len = clampf(absf(target.x-position.x)+38,60,224 if boss else 147)
	if move in ["种","雨"]:
		var n := 3 if boss else 1
		for j in n:
			var x := clampf(target.x+(j-int(n/2))*68,18,level.width-18)
			level.danger(self,x,35 if move=="种" else 24,46 if move=="种" else 195,wind+j*0.15)
	skill_started.emit(move)

func _shoot(angle: float, red := false, floor_shot := false) -> void:
	var p := Shot.new()
	var at := position-Vector2(0,10 if floor_shot else hit_height*0.57)
	var aim := Vector2(facing,0) if floor_shot else at.direction_to(target-Vector2(0,19))
	level.add_child(p)
	p.spawn(at,aim.rotated(angle),{"speed":(128+phase*21+zone*3) if boss else 114+zone*4,"reflectable":not red})

func _fire() -> void:
	beat = Beat.STRIKE
	struck = false
	length = 0.20
	match move:
		"绝":
			Signature.cast(self)
			length = 0.52
		"突","滚","俯":
			length = 0.31
			velocity.x = facing*dash_len/length
			if move=="俯": velocity.y = 105
		"跃":
			length = 0.52
			velocity.y = -305
			velocity.x = clampf((target.x-position.x)/length,-320,320)
		"波":
			_shoot(0,true,true)
			_shoot(PI,true,true)
		"追":
			_shoot(-0.06)
			_shoot(0.19)
		"扇","毒":
			var count := 2 if move=="扇" and boss else 1 if move=="扇" else 0
			for j in range(-count,count+1): _shoot(j*0.245, move=="毒" or (phase==3 and abs(j)==1))
		"环":
			var count := 10 if boss else 6
			for j in count: _shoot(TAU*j/count,phase==3 and j%2==1)
		"吸":
			_shoot(0)
		"震","爆","刺":
			Sparks.burst(level,position,glow,2)
			level.eye.shake(2.4,0.16)
		"种","雨": pass
		"夹":
			velocity.x = facing*132
			_shoot(0)
		"扛":
			velocity.x = facing*68
			_shoot(0,false,true)
		"咬":
			velocity.x = facing*154
			velocity.y = -114
		_:
			velocity.x = facing*47
	timer = length
	if boss: level.sound("swing_heavy" if move in ["扫","震","跃"] else "swing_light",-7)

func _area() -> Rect2:
	if move in ["跃","突","滚","俯"]:
		return Rect2(position-Vector2(26,43),Vector2(52,45))
	if move in ["震","爆","刺"]:
		return Rect2(position-Vector2(reach,34),Vector2(reach*2,36))
	return Rect2(position+Vector2(-reach if facing<0 else 0,-47 if boss else -33),Vector2(reach,47 if boss else 33))

func _melee() -> bool:
	return move in ["突","滚","俯","跃","震","爆","刺","闪","扫","夹","咬","扛"]

func _strike(_dt: float) -> void:
	if not struck and _melee() and _area().intersects(Rect2(player.position-Vector2(10,38),Vector2(20,38))):
		struck = true
		if not player.try_perfect_dodge():
			player.take_damage(2 if boss and move=="震" else 1,position.x)
	if timer<=0:
		velocity.x = 0
		_next()

func _draw() -> void:
	if not body: return
	var w := 33 if boss else 15
	draw_rect(Rect2(-w,0,w*2,3),Color(0,0,0.12,0.38))
	if marked:
		var c := Vector2(0,-hit_height-19)
		draw_circle(c,6,Color("#36233d"))
		draw_polyline(PackedVector2Array([c-Vector2(0,6),c+Vector2(5,0),c+Vector2(0,6),c-Vector2(5,0),c-Vector2(0,6)]),Color("#ffdb68"),2)
	if not boss and hp<max_hp:
		draw_rect(Rect2(-13,-hit_height-10,26,3),Color("#14162a"))
		draw_rect(Rect2(-12,-hit_height-9,24.0*hp/max_hp,1),glow)
	if shift:
		draw_arc(Vector2(0,-hit_height/2),49,0,TAU,24,Color(glow,0.7),2)
	if beat==Beat.TELL:
		var k := clampf(1-timer/wind,0,1)
		var c := Vector2(0,-hit_height-7)
		draw_arc(c,6,0,TAU,14,Color("#341632"),3)
		draw_arc(c,6,-PI/2,TAU*k-PI/2,16,Color("#ffdd84"),2)
		if move in ["突","滚","俯"]:
			draw_dashed_line(Vector2(0,-10),Vector2(facing*dash_len,-10),Color("#ff7794"),2,5)
		elif move=="跃":
			draw_arc(target-position,26,PI,TAU,18,Color("#ff7794"),2)
		elif move=="绝":
			draw_arc(Vector2(0,-50),37+11*k,-TAU*k,TAU*k,32,glow,2)
			for i in 6:
				var v := Vector2(0,-50)+Vector2.from_angle(time*3+i*TAU/6)*42
				draw_rect(Rect2(v.round(),Vector2(4,4)),Color("#fff5b1"))
		elif _melee():
			var rect := _area()
			rect.position -= position
			draw_rect(rect,Color(1,0.18,0.33,k*0.17))
			draw_line(Vector2(rect.position.x,0),Vector2(rect.end.x,0),Color("#ff7794"),2)
		else:
			draw_circle(Vector2(0,-hit_height*0.58),4+k*6,Color(glow,0.75))
	elif beat==Beat.STRIKE and _melee():
		var c := Vector2(0,-24)
		var a := (0.0 if facing>0 else PI)+facing*(0.85-1.7*timer/length)
		for i in 3:
			draw_arc(c,reach*(0.75+i*0.08),a-0.82,a+0.82,20,Color(glow,0.35+i*0.3),2)
