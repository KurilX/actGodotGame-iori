extends CharacterBody2D
## Combat reads an authored graph at move boundaries; actions lock aim before impact.
## Chains can only switch phase during recovery, never in the middle of a tell.
const Book := preload("res://src/campaign/book.gd")
const Shot := preload("res://src/enemies/projectile.gd")
const Sparks := preload("res://src/campaign/sparks.gd")
const Score := preload("res://src/campaign/foe_score.gd")
const Gesture := preload("res://src/campaign/foe_gesture.gd")
enum Beat { STALK, TELL, STRIKE, REST, STUN, LINK }
signal died(foe: Node)
signal boss_died
signal skill_started(move: String)
const Signature := preload("res://src/campaign/signature.gd")
const LABEL := {"突":"穿阵","扫":"横斩","波":"地波","闪":"背袭","震":"裂地","种":"荆种","跃":"坠击","扇":"扇射","环":"星环","雨":"落雨","吸":"牵引","咬":"咬","rake":"回身扫","vault":"弧跃","brace":"守势突进","glide":"低空掠袭"}
const SECOND := ["咬","追","扫","跃","扇","夹","刺","波","突","追","雨","闪"]
var level: Node2D
var player: CharacterBody2D
var region: Dictionary
var role: int
var zone: int
var title: String
var boss := false
var phase := 1
var score := Score.new()
var gesture: Node2D
var motion_frames := {}
var outcome := "miss"
var held_marks: Array[Node2D] = []
var cue_after := 0.0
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
var landing: Vector2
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
	for key in ["coil","follow","recover"]:
		var path := "res://art/thread/foe_motion/z%02d_r%d_%s.png"%[zone,role,key]
		if ResourceLoader.exists(path): motion_frames[key] = load(path)
	gesture = Gesture.new()
	gesture.z_index = 1
	gesture.use_parent_material = false
	add_child(gesture)
	if boss: score.bind(zone,region.chains)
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
		_clear_marks()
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
			_cancel_chain()
			cooldown = 0
			armor = 0
			velocity.x = signf(position.x-from_x)*156
		elif not shift and break_cd<=0 and armor>=28+zone and beat==Beat.TELL and move!="绝":
			break_cd = 4.4
			armor = 0
			beat = Beat.STUN
			timer = 0.67
			_cancel_chain()
			level.feedback.armor_break(self)
			level.notice("破势   ·   追击",0.65)
	elif not braced and (beat!=Beat.STRIKE or damage>=4):
		_cancel_chain()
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
			if timer<=0: _fire()
		Beat.STRIKE:
			_strike(dt)
		Beat.LINK:
			velocity.x = move_toward(velocity.x,0,710*dt)
			if timer<=0: _next()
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
	Gesture.pose(self)
	gesture.queue_redraw()
	queue_redraw()

func _begin_chain() -> void:
	cycle += 1
	if boss:
		var next := 3 if hp*3<=max_hp else 2 if hp*3<=max_hp*2 else 1
		if next!=phase:
			phase = next
			gesture.phase_turn()
			shift = false
			break_cd = 2.35
			level.eye.shake(3,0.21)
			## Phase variation is now an authored local crest, not a generic screen burst.
		_start_move(score.begin(phase,cycle,time,absf(player.position.x-position.x),_airborne()))
	else:
		var dx := absf(player.position.x-position.x)
		sequence = ""
		# Teach the native action first. Every third turn exposes an anatomy-
		# specific alternate, not merely a faster copy of the same hit.
		var opening: String = region.ai[role]
		if cycle%3==0:
			opening = ["vault","glide","brace"][role]
		elif cycle%3==2 and role==0:
			opening = SECOND[zone] if dx>46 else "rake"
		elif cycle%3==2 and role==1:
			opening = "追" if dx>100 else "扇"
		elif cycle%3==2 and role==2 and zone>=4:
			sequence = "扫"
		_start_move(opening)

func _airborne() -> bool:
	return player.position.y < position.y-32.0

func _clear_marks() -> void:
	for mark in held_marks:
		if is_instance_valid(mark): mark.queue_free()
	held_marks.clear()

func _cancel_chain() -> void:
	score.cancel()
	sequence = ""
	_clear_marks()

func _next() -> void:
	var action := ""
	if boss:
		action = score.advance(time,absf(player.position.x-position.x),_airborne(),outcome)
	elif not sequence.is_empty():
		action = sequence[0]
		sequence = sequence.substr(1)
	if action.is_empty():
		beat = Beat.REST
		timer = 1.02-0.10*phase if boss else 0.86
		return
	_start_move(action)

func _start_move(action: String) -> void:
	move = action
	outcome = "miss"
	beat = Beat.TELL
	target = player.position
	if move=="闪":
		if level.eye.allow_shake: Sparks.burst(level,position-Vector2(0,35),glow)
		position.x = clampf(target.x+signf(target.x-position.x)*(68 if boss else 36),36,level.width-36)
		position.y = level.ground(position.x,target.y)
	facing = 1 if target.x>=position.x else -1
	wind = (0.55-phase*0.055 if boss else 0.52)-zone*0.006
	if move in ["震","雨","吸","爆","跃"]: wind += 0.18
	if move in ["brace","vault","glide"]: wind += 0.10
	wind = maxf(wind,0.42 if boss else 0.46)
	if move=="绝":
		wind = 0.79
		level.notice(Signature.NAMES[zone]+"    ·    "+("终式" if phase==3 else "变招"),0.86)
	timer = wind
	reach = 86 if boss else 42
	if move=="夹": reach = 62
	if move=="rake": reach = 64 if boss else 38
	if move=="brace": reach = 72 if boss else 48
	if move in ["震","爆","刺"]: reach = 74 if boss else 48
	dash_len = clampf(absf(target.x-position.x)+38,60,224 if boss else 147)
	landing = target
	if move in ["跃","vault"]:
		var travel := 166.4 if move=="跃" else 84.13
		landing.x = clampf(position.x+clampf(target.x-position.x,-travel,travel),22,level.width-22)
		landing.y = level.ground(landing.x,position.y)
	if move=="glide": dash_len = minf(dash_len,116 if boss else 80)
	if move in ["种","雨"]:
		var n := 3 if boss else 1
		for j in n:
			var x := clampf(target.x+(j-int(n/2))*68,18,level.width-18)
			var mark: Node2D = level.danger(self,x,35 if move=="种" else 24,46 if move=="种" else 195,wind+j*0.15)
			mark.held = true
			held_marks.append(mark)
	if boss:
		if _uses_armor_cue():
			level.sound("foe_armor_tell",-10)
		else:
			level.sound("foe_chime" if move=="绝" else "foe_draw",-11 if move=="绝" else -14)
	skill_started.emit(move)

# Only moves with a heavy ground strike use the new two-part boss cue.
# Keep summons, rushes and the signature warning recognizable.
func _uses_armor_cue() -> bool:
	return boss and move in ["震", "爆", "波"]


func _shoot(angle: float, red := false, floor_shot := false) -> void:
	var p := Shot.new()
	var at := position-Vector2(0,10 if floor_shot else hit_height*0.57)
	var aim := Vector2(facing,0) if floor_shot else at.direction_to(target-Vector2(0,19))
	level.add_child(p)
	p.spawn(at,aim.rotated(angle),{"speed":(128+phase*21+zone*3) if boss else 114+zone*4,"reflectable":not red})

func _fire() -> void:
	beat = Beat.STRIKE
	struck = false
	for mark in held_marks:
		if is_instance_valid(mark):
			mark.age = wind
			mark.held = false
	held_marks.clear()
	length = 0.20
	match move:
		"绝":
			Signature.cast(self)
			length = 0.52
		"rake":
			length = 0.25
			velocity.x = facing*(95 if boss else 78)
		"brace":
			length = 0.25
			velocity.x = facing*(117 if boss else 80)
		"glide":
			length = 0.40
			velocity.x = facing*dash_len/length
			velocity.y = clampf((target.y-position.y-24)/length-192,-225,42)
		"vault":
			length = 0.47
			velocity.y = -245
			velocity.x = clampf((target.x-position.x)/length,-179,179)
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
			if not boss and level.eye.allow_shake: Sparks.burst(level,position,glow,2)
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
	# Per foe and shared pool bounds: ambient foes never drown a boss warning.
	if boss or (absf(player.position.x-position.x)<170 and time>=cue_after):
		cue_after = time+1.20
		var cue := "foe_armor_land" if _uses_armor_cue() else "foe_"+Gesture.family(move)
		level.sound(cue,-5 if boss else -13)

func _area() -> Rect2:
	if move in ["跃","突","滚","俯","glide","vault"]:
		return Rect2(position-Vector2(26,43),Vector2(52,45))
	if move in ["震","爆","刺"]:
		return Rect2(position-Vector2(reach,34),Vector2(reach*2,36))
	return Rect2(position+Vector2(-reach if facing<0 else 0,-47 if boss else -33),Vector2(reach,47 if boss else 33))

func _melee() -> bool:
	return move in ["突","滚","俯","跃","震","爆","刺","闪","扫","夹","咬","扛","rake","brace","vault","glide"]

func _strike(dt: float) -> void:
	if move=="吸": player.velocity.x += signf(position.x-player.position.x)*850*dt
	if not struck and _melee() and _area().intersects(Rect2(player.position-Vector2(10,38),Vector2(20,38))):
		struck = true
		if player.try_perfect_dodge():
			outcome = "evaded"
		else:
			var before: int = player.get_hearts()
			player.take_damage(2 if boss and move=="震" else 1,position.x)
			outcome = "touched" if player.get_hearts()<before else "evaded"
	if timer<=0:
		velocity.x = 0
		# Dead space before the next telegraph; a dodge/whiff cannot cause
		# an instant damaging branch. Actual aim is frozen in _start_move.
		beat = Beat.LINK
		timer = (0.18 if boss else 0.20) if outcome!="miss" else 0.27

func _draw() -> void:
	if not body: return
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
		if move in ["突","滚","俯","glide"]:
			draw_dashed_line(Vector2(0,-10),Vector2(facing*dash_len,-10),Color("#ff7794"),2,5)
		elif move in ["跃","vault"]:
			var delta_x := landing.x-position.x
			var prev := Vector2(0,-22)
			var duration := 0.47 if move=="vault" else 0.52
			var up := -245.0 if move=="vault" else -305.0
			for seg in range(1,9):
				var u := seg/8.0
				var sec := duration*u
				var here := Vector2(delta_x*u,-22+up*sec+600.0*sec*sec).round()
				if seg%2==1: draw_line(prev,here,Color("#ff7794"),1)
				prev = here
			draw_arc(landing-position,26,PI,TAU,18,Color("#ff7794"),2)
		elif move=="绝":
			draw_arc(Vector2(0,-50),37+11*k,-TAU*k,TAU*k,32,glow,2)
			for i in 6:
				var v := Vector2(0,-50)+Vector2.from_angle((time*3 if level.eye.allow_shake else 0.0)+i*TAU/6)*42
				draw_rect(Rect2(v.round(),Vector2(4,4)),Color("#fff5b1"))
		elif _melee():
			var rect := _area()
			rect.position -= position
			draw_rect(rect,Color(1,0.18,0.33,k*0.17))
			draw_line(Vector2(rect.position.x,0),Vector2(rect.end.x,0),Color("#ff7794"),2)
		else:
			draw_circle(Vector2(0,-hit_height*0.58),4+k*6,Color(glow,0.75))
	elif beat==Beat.STRIKE and _melee():
		# Keep the stroke inside the *actual* moving damage box. A short air
		# tackle must not display the same 86-pixel swing as a long sweep.
		var rect := _area()
		rect.position -= position
		var mid := rect.get_center()
		var edge := rect.end.x-2 if facing>0 else rect.position.x+2
		var near_x := rect.position.x+3 if facing>0 else rect.end.x-3
		var pulse := clampf(timer/maxf(0.01,length),0,1)
		var light := Color(glow,0.65+0.28*pulse)
		match Gesture.family(move):
			"rush":
				for j in [0.30,0.64]: draw_line(Vector2(near_x,rect.position.y+rect.size.y*j),Vector2(edge,mid.y),light,2)
			"vault":
				draw_polyline(PackedVector2Array([Vector2(mid.x-facing*9,mid.y-3),Vector2(mid.x,rect.end.y-4),Vector2(mid.x+facing*9,mid.y-3)]),light,2)
			"weight":
				draw_line(Vector2(near_x,rect.end.y-3),Vector2(edge,rect.end.y-3),light,2)
				draw_line(Vector2(edge,rect.end.y-3),Vector2(edge,rect.end.y-12),light,2)
			_:
				draw_polyline(PackedVector2Array([Vector2(near_x,rect.position.y+4),Vector2(mid.x,rect.position.y+7),Vector2(edge,mid.y),Vector2(edge-facing*5,rect.end.y-2)]),light,2)
