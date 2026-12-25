extends CharacterBody2D
## Four forestalled processions, with separate silhouettes, recoveries and counters.
## Geometry is shared by telegraph, active paint and hit detection. Coordinates are
## world-space to keep a locked mark fixed even when the creature changes position.
signal died(foe:Node)
signal skill_started(move:String)
const META := {
	"scribe":[0,11,18,35.0],"hound":[1,9,28,20.0],
	"reliquary":[2,18,25,38.0],"chorister":[3,16,22,44.0]}
const MOVES := {
	"scribe":["crossquill","wax_seal","palimpsest"],
	"hound":["low_rush","double_bound","false_retreat"],
	"reliquary":["shield_check","stone_step","open_rose","vigil"],
	"chorister":["broken_ring","staff_rest","antiphon","three_notes"]}
# Telegraph, active and vulnerable recovery (seconds).
const TIME := {
	"crossquill":[.62,.79,.68],"wax_seal":[.75,.53,.77],"palimpsest":[.43,.63,.66],
	"low_rush":[.59,.42,.72],"double_bound":[.74,.88,.81],"false_retreat":[.53,.43,.83],
	"shield_check":[.78,.42,.95],"stone_step":[.86,.76,1.03],"open_rose":[.91,.72,1.04],"vigil":[.75,.68,.99],
	"broken_ring":[.82,.94,.76],"staff_rest":[.95,.74,.8],"antiphon":[.98,1.28,1.07],"three_notes":[.79,1.17,.78]}
const ROW_TITLES:={"scribe":"折羽抄经鸦","hound":"绛窗猎犬","reliquary":"行龛卫","chorister":"失谱唱诗灵"}
const RANGE := {"scribe":220., "hound":170.,"reliquary":138.,"chorister":194.}
const CELL := Vector2(80,64)
const FRAME_FILE := "res://art/bloodmoon/middle_vespers.png"
const ROSE:=Color("#ff627c")
const WINE:=Color("#873659")
const GOLD:=Color("#ffc688")
const IVORY:=Color("#fff0cf")
const STEEL:=Color("#a9c2ed")
enum Beat { REST, WARN, ACTIVE, RECOVER }
var kind:="scribe"
var title:=""
var hp:=1
var max_hp:=1
var player:CharacterBody2D
var home:=Vector2.ZERO
var bounds:=Rect2()
var sprite:Sprite2D
var body_shape:CollisionShape2D
var stage:=Beat.REST
var phase_age:=0.
var age:=0.
var rest:=.6
var skill:=""
var face:=1
var counter:=0
var configured:=false
var dead:=false
var flash:=0.
var blocked_flash:=0.
var vigil_charged:=false
var lock_point:=Vector2.ZERO
var lock_origin:=Vector2.ZERO
var travel_axis:=Vector2.RIGHT
var travel_range:=100.
var gap_angle:=0.
var hop_count:=0
var strike_connected:=false
var last_used:Dictionary={}
var last_action:=""
var guard_memory:=0.
var visited_moves:Dictionary={}
static var _frames:Texture2D
var grounded_sprite:=true

func _ready()->void:
	texture_filter=CanvasItem.TEXTURE_FILTER_NEAREST
	collision_layer=4;collision_mask=1
	add_to_group("enemy");add_to_group("hurtable")
	z_index=7
	body_shape=CollisionShape2D.new()
	var shape:=RectangleShape2D.new();shape.size=Vector2(18,35)
	body_shape.shape=shape;add_child(body_shape)
	sprite=Sprite2D.new();sprite.region_enabled=true
	if _frames==null:
		if ResourceLoader.exists(FRAME_FILE):
			_frames=load(FRAME_FILE) as Texture2D
		elif FileAccess.file_exists(FRAME_FILE):
			var img:=Image.load_from_file(FRAME_FILE)
			if img!=null and not img.is_empty():_frames=ImageTexture.create_from_image(img)
	sprite.texture=_frames;sprite.position=Vector2(0,-30);add_child(sprite)
	set_physics_process(false)

func setup(kind_id:String, target:CharacterBody2D, base:Vector2, limits:Rect2)->void:
	assert(MOVES.has(kind_id))
	kind=kind_id;title=ROW_TITLES[kind];player=target;home=base
	bounds=limits if limits.has_area() else Rect2(home-Vector2(128,110),Vector2(256,115))
	max_hp=int(META[kind][1]);hp=max_hp
	grounded_sprite=kind=="hound" or kind=="reliquary"
	var h:=float(META[kind][3])
	(body_shape.shape as RectangleShape2D).size=Vector2(float(META[kind][2]),h)
	body_shape.position=Vector2(0,-h*.5)
	position=home-Vector2(0,0 if grounded_sprite else 8)
	counter=0;rest=.65;configured=true
	set_physics_process(true);_pose()

func _center()->Vector2:return global_position+Vector2(0,-float(META[kind][3])*.53)
func _pcenter()->Vector2:return player.global_position+Vector2(0,-20)
func _target_near()->bool:
	var delta:=_pcenter()-_center()
	return absf(delta.x)<=float(RANGE[kind]) and absf(delta.y)<92

func _start_next()->void:
	_begin_skill(_choose_action())

func _choose_action()->String:
	# Distance, height, wounds and a real previous shield contact bias the next
	# move. A bounded anti-repeat penalty and growing recency bonus preserve
	# variety without randomising telegraphs once an action has started.
	var dx:=absf(_pcenter().x-_center().x)
	var elevated:=_pcenter().y<_center().y-13.
	var weak:=hp*2<max_hp
	var best:=""
	var top:=-INF
	for m:String in MOVES[kind]:
		var score:=0.
		match m:
			"crossquill":score=1.7 if dx>86. or elevated else .6
			"wax_seal":score=1.35 if dx>48. and not elevated else .3
			"palimpsest":score=2.35 if dx<52. else (1.5 if weak else .2)
			"low_rush":score=1.8 if dx>78. and not elevated else .6
			"double_bound":score=2.4 if elevated else 1.15
			"false_retreat":score=2.15 if dx<54. or weak else .3
			"shield_check":score=1.75 if dx<54. else .35
			"stone_step":score=1.55 if not elevated and dx>=48. and dx<92. else .6
			"open_rose":score=2.05 if dx>=92. or elevated else .3
			"vigil":score=2.55 if guard_memory>0. else (1.6 if weak else .3)
			"broken_ring":score=1.85 if dx<64. else .4
			"staff_rest":score=1.6 if dx>=64. and not elevated else .45
			"antiphon":score=2.2 if weak else (1.35 if dx>=78. else .45)
			"three_notes":score=2.15 if elevated or dx>=142. else .65
		var previous:=int(last_used.get(m,-1))
		score+=.34*float(counter-previous)
		if last_action==m:score-=2.9
		if score>top:top=score;best=m
	return best

func _begin_skill(id:String)->void:
	skill=id;last_used[skill]=counter;counter+=1;last_action=skill
	stage=Beat.WARN;phase_age=0.;hop_count=0;strike_connected=false;vigil_charged=false
	var dx:=_pcenter().x-_center().x
	if absf(dx)>1.:face=1 if dx>0. else -1
	lock_point=_pcenter();lock_origin=_center()
	travel_axis=(lock_point-lock_origin).normalized()
	if travel_axis.length_squared()<.01:travel_axis=Vector2(face,0)
	travel_range=clampf(absf(dx)+10.,35.,124.)
	gap_angle=travel_axis.angle()+(.42 if counter%2 else -.42)
	visited_moves[skill]=true
	skill_started.emit(skill)

func _physics_process(dt:float)->void:
	if dead or not configured or not is_instance_valid(player):return
	age+=dt;guard_memory=maxf(0.,guard_memory-dt);flash=maxf(0,flash-dt);blocked_flash=maxf(0,blocked_flash-dt)
	if stage==Beat.REST:
		rest=maxf(0.,rest-dt)
		if _target_near() and rest<=0.:_start_next()
	else:
		phase_age+=dt
		var length:=float(TIME[skill][stage-1])
		if phase_age>=length:
			stage+=1;phase_age=0.
			if stage>Beat.RECOVER:
				stage=Beat.REST;rest=.46 if kind=="hound" else .72
				skill=""
	_motion(dt)
	if stage==Beat.ACTIVE and not strike_connected:
		var target:=_pcenter()
		# Test the inset torso axis, not a single point; both the raised/lowered
		# warning marks and airborne dodges use the same world-space primitives.
		for shape in _marks(false):
			if _contact(shape,target):
				strike_connected=true
				if player.has_method("take_damage"):player.take_damage(1,global_position.x)
				break
	_pose();queue_redraw()

func _motion(dt:float)->void:
	var vx:=0.
	if stage==Beat.REST:
		if kind=="hound" and _target_near():
			var dx:=player.global_position.x-global_position.x
			if absf(dx)>82.:vx=signf(dx)*30.
			if absf(dx)>1.:face=1 if dx>0. else -1
		elif kind=="reliquary" and _target_near() and absf(global_position.x-player.global_position.x)>68.:
			vx=signf(player.global_position.x-global_position.x)*14.
	if stage==Beat.WARN and skill=="false_retreat":
		vx=-face*105. if phase_age<.27 else 0.
	if stage==Beat.ACTIVE:
		match skill:
			"palimpsest":vx=-face*106. if phase_age<.36 else 0.
			"low_rush":vx=face*travel_range/.42
			"false_retreat":vx=face*minf(325.,(travel_range+20.)/.43)
			"double_bound":
				vx=face*104.
				if (hop_count==0 or (hop_count==1 and phase_age>.44)) and is_on_floor():
					hop_count+=1;velocity.y=-170.
			"shield_check":vx=face*128.
	if grounded_sprite:
		velocity.x=vx;velocity.y=minf(velocity.y+1040.*dt,450.)
		move_and_slide()
	else:
		position.x+=vx*dt
		position.y=home.y-8.+roundf(sin(age*3.6)*1.6)
	var minx:=maxf(bounds.position.x+12,home.x-150.)
	var maxx:=minf(bounds.end.x-12,home.x+150.)
	if minx<=maxx:position.x=clampf(position.x,minx,maxx)
	if position.y>home.y+100.:position=home;velocity=Vector2.ZERO

func take_hit(damage:int,from_x:float)->void:
	if dead or damage<=0:return
	var frontal:=float(face)*(from_x-global_position.x)>1.
	# The old shrine doors are not permanent armor. Flanking bypasses them;
	# shooting the open rose and all recoveries are fully vulnerable.
	var guarding:=kind=="reliquary" and frontal and stage!=Beat.RECOVER and not (skill=="open_rose" and stage==Beat.ACTIVE)
	if guarding:
		blocked_flash=.13;guard_memory=3.5
		if skill=="vigil":vigil_charged=true
		queue_redraw();return
	hp=maxi(0,hp-damage);flash=.13
	if hp==0:
		dead=true;set_physics_process(false);set_deferred("collision_layer",0)
		remove_from_group("hurtable");remove_from_group("enemy")
		died.emit(self);queue_free()
	else:_pose()

func _pose()->void:
	if not sprite:return
	var pose:=2 if stage==Beat.ACTIVE else 1 if stage==Beat.WARN else 0
	if skill=="vigil" and stage==Beat.ACTIVE and not vigil_charged:pose=1
	sprite.region_rect=Rect2(CELL*Vector2(pose,int(META[kind][0])),CELL)
	sprite.flip_h=face<0
	var bob:=roundf(sin(age*8.0)*.75) if stage==Beat.REST else 0.
	sprite.position=Vector2(0,-30.+bob+(1 if stage==Beat.RECOVER else 0))
	sprite.modulate=Color("#ffb0bc") if flash>0. else (Color("#ffe7b0") if blocked_flash>0. else Color.WHITE)

# [type, start/center, end/radius, half-width, gap angle, half-gap angle]
func _line(a:Vector2,b:Vector2,r:float)->Array:return ["line",a,b,r]
func _dot(a:Vector2,r:float)->Array:return ["dot",a,r]
func _ring(a:Vector2,r:float,thick:float,gap:float,half_gap:float)->Array:return ["ring",a,r,thick,gap,half_gap]
func _marks(preview:bool)->Array:
	var marks:Array=[]
	var t:=phase_age if not preview else 0.
	var o:=lock_origin
	var p:=lock_point
	var axis:=Vector2(float(face),0.)
	var h:=float(META[kind][3])
	match skill:
		"crossquill":
			for j in 3:
				if preview or (t>=j*.24 and t<j*.24+.20):
					var c:=p+Vector2((j-1)*20.,0)
					var slash:=Vector2(11.,17.*(1 if j%2==0 else -1))
					marks.append(_line(c-slash,c+slash,2.5))
		"wax_seal":
			for j in [-1,0,1]:
				var c:=Vector2(p.x+j*38.,home.y-5.)
				if preview or t>.1:marks.append(_dot(c,8.))
		"palimpsest":
			if preview or t>.18:marks.append(_line(o-Vector2(0,16),o+Vector2(0,15),6.))
		"vigil":
			if preview or (vigil_charged and t>.27):
				var endpoint:=o+axis*83.
				marks.append(_line(o+axis*14.,endpoint,4.))
		"low_rush","false_retreat","shield_check":
			var c:=_center()+Vector2(face*9,0)
			var r:=8. if kind=="hound" else 11.
			if preview:
				marks.append(_line(o,o+axis*minf(travel_range,54. if kind=="reliquary" else 124.),2.))
			else:marks.append(_line(c-Vector2(0,h*.17),c+Vector2(0,h*.17),r))
		"double_bound":
			if preview:
				for j in 2:
					var a:=o+axis*(j*45.)
					marks.append(_line(a,a+axis*22.-Vector2(0,14),1.))
					marks.append(_line(a+axis*22.-Vector2(0,14),a+axis*45.,1.))
			else:
				marks.append(_dot(_center()+axis*8.,9.))
		"stone_step":
			for side in [-1.,1.]:
				var lx:float=o.x+float(side)*(96. if preview else 10.+t/.76*95.)
				marks.append(_line(Vector2(lx,home.y-8),Vector2(lx,home.y-2),3.))
		"open_rose":
			if preview or t>.10:marks.append(_line(o,o+travel_axis*139.,4.))
		"broken_ring":
			marks.append(_ring(o,83. if preview else 8.+119.*t,3.,gap_angle,.37))
		"staff_rest":
			var baseline:=lock_point.y
			# Two distinct glowing ledger lines with a walkable central rest.
			if preview or t>.08:
				for dy in [-23.,23.]:
					marks.append(_line(Vector2(o.x-116,baseline+dy),Vector2(o.x+116,baseline+dy),2.5))
		"antiphon":
			for j in 2:
				var b:=o+axis*(j*44.)
				var st:=t-j*.38
				if preview or (st>=0. and st<=.80):
					marks.append(_ring(b,49. if preview else 5.+108.*st,2.8,gap_angle+(PI if j==1 else 0.),.49))
		"three_notes":
			for j in 3:
				var st:=t-j*.19
				var dir:=travel_axis.rotated((j-1)*.20)
				if preview:marks.append(_line(o+dir*26.,o+dir*68.,1.))
				elif st>=0.:marks.append(_dot(o+dir*(11.+st*146.),4.))
	return marks

func _contact(s:Array,c:Vector2)->bool:
	var a:Vector2=s[1]
	for offset in [-12.,0.,12.]:
		var point:=c+Vector2(0,offset)
		match s[0]:
			"line":
				if Geometry2D.get_closest_point_to_segment(point,a,s[2]).distance_to(point)<=float(s[3])+6.:return true
			"dot":
				if a.distance_to(point)<=float(s[2])+6.:return true
			"ring":
				var v:=point-a
				if absf(v.length()-float(s[2]))<=float(s[3])+4. and absf(angle_difference(float(s[4]),v.angle()))>float(s[5]):return true
	return false

func _draw()->void:
	if not configured or dead:return
	if blocked_flash>0.:
		draw_arc(Vector2(face*5.,-20),17.,-.88 if face>0 else 2.26,.88 if face>0 else 4.02,8,IVORY,2.)
	if stage not in [Beat.WARN,Beat.ACTIVE]:return
	var preview:=stage==Beat.WARN
	var col:Color=Color(GOLD,.74) if preview else IVORY
	var fill:Color=Color(WINE,.30) if preview else Color(ROSE,.78)
	for s in _marks(preview):
		var a:Vector2=to_local(s[1]).round()
		match s[0]:
			"line":
				var b:Vector2=to_local(s[2]).round()
				var thickness:=float(s[3])*2.
				if preview:
					var steps:=maxi(1,int(a.distance_to(b)/7.))
					for j in steps:
						var u:=float(j)/steps
						draw_line(a.lerp(b,u).round(),a.lerp(b,u+.45/steps).round(),col,1.)
				else:
					draw_line(a,b,fill,maxf(2.,thickness));draw_line(a,b,col,1.)
			"dot":
				draw_arc(a,float(s[2]),0,TAU,14,col,1.)
				if not preview:draw_circle(a,float(s[2])-1.,fill)
			"ring":
				var start:=float(s[4])+float(s[5]);var finish:=float(s[4])+TAU-float(s[5])
				for j in 32:
					if preview and j%3==2:continue
					var v0:=Vector2.from_angle(lerpf(start,finish,j/32.))*float(s[2])
					var v1:=Vector2.from_angle(lerpf(start,finish,(j+1)/32.))*float(s[2])
					draw_line((a+v0).round(),(a+v1).round(),col if preview else fill,1. if preview else 3.)
				for ang in [start,finish]:
					var v:=Vector2.from_angle(ang)*float(s[2]);draw_rect(Rect2((a+v).round(),Vector2(2,2)),STEEL)
