extends Node2D
## Presentation only. The attack controller owns time, target selection and damage.
## Trails read its actual rectangle at draw time; impacts stay pinned to world space.
const SILK := Color("#b7ecdf")
const NEEDLE := Color("#fbf2d6")
const HEM := Color("#456585")
const GOLD := Color("#f4ab66")
const VERMILION := Color("#e95f71")
const INK := Color("#24233d")
const LIMIT := 8
# Cubic control points in the active collision rectangle (0..1, facing right).
const PATTERNS := [
	[Vector2(.03,.76), Vector2(.25,.52), Vector2(.72,.47), Vector2(.98,.34)],
	[Vector2(.96,.19), Vector2(.84,.50), Vector2(.43,.78), Vector2(.08,.62)],
	[Vector2(.09,.05), Vector2(.63,.03), Vector2(.96,.47), Vector2(.77,.95)],
	[Vector2(.04,.73), Vector2(.34,.71), Vector2(.71,.50), Vector2(.99,.36)],
	[Vector2(.10,.81), Vector2(.36,.20), Vector2(.86,.16), Vector2(.98,.57)],
	[Vector2(.13,.92), Vector2(.53,.87), Vector2(.96,.45), Vector2(.79,.04)],
	[Vector2(.04,.09), Vector2(.72,.01), Vector2(.97,.58), Vector2(.68,.97)]
]
var actor
var camera: Camera2D
var sound_bus: Node
var shape: CollisionShape2D
var pattern := -1
var side := 1
var age := 1.0
var span := .16
var impacts: Array[Dictionary] = []
var contact_voiced := false
var break_id := 0
var break_tick := -1
var swing_serial := 0
var contact_serial := 0
var voice_serial := 0
var last_contact := ""
var last_voice := ""
var last_point := Vector2.ZERO

func bind(p, cam: Camera2D, audio: Node) -> void:
	actor = p
	camera = cam
	sound_bus = audio
	shape = p.get_node("AttackHitbox/CollisionShape2D")
	z_index = 51
	p.slash_requested.connect(_swing)
	p.hit_landed.connect(_contact)
	p.attack_segment_done.connect(_swing_done)
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST

func _swing_done(_heavy: bool) -> void:
	age = span
	queue_redraw()

func quiet() -> bool:
	return is_instance_valid(camera) and camera.get_script()==preload("res://src/campaign/eye.gd") and not camera.get("allow_shake")

func _swing(_origin,_a,_b,_r,col: Color,_weight,_dur,facing: int,heavy: bool) -> void:
	# Legacy sends a translucent second event for a heavy swing; ours has its own braid.
	if col.a < .8: return
	var idx: int = actor.get_heavy_index() if heavy else actor.get_combo_index()
	pattern = 4+clampi(idx,0,2) if heavy else clampi(idx,0,3)
	match str(actor.move_name):
		"落针": pattern = 6
		"挑月": pattern = 5
		"引线","穿梭","飞梭": pattern = 3
	side = facing
	var move: Dictionary = actor._current_seg()
	span = maxf(.06, float(move.hit_off) - float(move.hit_on))
	age = 0
	contact_voiced = false
	swing_serial += 1
	queue_redraw()

func _rect() -> Rect2:
	var sz: Vector2 = (shape.shape as RectangleShape2D).size
	return Rect2(to_local(shape.global_position)-sz*.5,sz)

func _contact_point(target) -> Vector2:
	var box := _rect()
	var src: Vector2 = to_local(target.global_position)
	var collider: CollisionShape2D = target.get_node_or_null("CollisionShape2D")
	if collider == null:
		collider = target.find_child("CollisionShape2D",true,false)
	var penetration := box
	if collider and collider.shape is RectangleShape2D:
		var sz: Vector2 = collider.shape.size * collider.global_scale.abs()
		var bounds := Rect2(to_local(collider.global_position)-sz*.5,sz)
		var intersection := box.intersection(bounds)
		if intersection.has_area(): penetration = intersection
		src = bounds.get_center()
	else:
		src.y -= 16
	return src.clamp(penetration.position,penetration.end).round()

func _contact(target, _damage: int) -> void:
	if not is_instance_valid(target) or not target is Node2D: return
	# Armor break is reported synchronously by take_hit before player.hit_landed.
	if target.get_instance_id()==break_id and Engine.get_physics_frames()==break_tick: return
	var heavy: bool = actor.is_heavy_attack
	var at := _contact_point(target)
	_add("heavy" if heavy else "light",at)
	if not contact_voiced:
		var i: int = actor.get_heavy_index() if heavy else actor.get_combo_index()
		_voice("hammer" if heavy else "needle",(-2.0+i*.6) if heavy else (-5.0+i*.7))
		if camera and camera.has_method("shake"):
			camera.call("shake", 1.8+i*.65 if heavy else .52+i*.18, .115 if heavy else .065)
		contact_voiced = true

func armor_break(target: Node2D) -> void:
	break_id = target.get_instance_id()
	break_tick = Engine.get_physics_frames()
	# A skill can also break armor without a melee overlap.
	var melee: bool = shape and actor.state == actor.State.ATTACK and actor._hitbox.can_strike
	var at := _contact_point(target) if melee else to_local(target.global_position)-Vector2(0,target.get("hit_height")*.52)
	_add("break",at)
	_voice("fracture",-1.5)
	if camera and camera.has_method("shake"): camera.call("shake",3.7,.15)
	if melee: contact_voiced = true

func _voice(key: String, db: float) -> void:
	last_voice = key
	voice_serial += 1
	if not is_instance_valid(sound_bus): sound_bus = get_tree().root.find_child("AudioMgr",true,false)
	if is_instance_valid(sound_bus): sound_bus.play_sfx(key,db)

func _add(kind: String,at: Vector2) -> void:
	if impacts.size()>=LIMIT: impacts.pop_front()
	var lifetime := .19 if kind=="light" else .26 if kind=="heavy" else .38
	impacts.append({"kind":kind,"at":at,"side":actor.facing,"age":0.0,"life":lifetime})
	contact_serial += 1
	last_contact = kind
	last_point = at
	queue_redraw()

func _process(delta: float) -> void:
	if age>=span and impacts.is_empty(): return
	age += delta
	for i in range(impacts.size()-1,-1,-1):
		impacts[i].age += delta
		if impacts[i].age>=impacts[i].life: impacts.remove_at(i)
	queue_redraw()

func _path(u: float,box: Rect2) -> Vector2:
	var row: Array = PATTERNS[pattern]
	var p: Vector2 = row[0].bezier_interpolate(row[1],row[2],row[3],u)
	if side<0: p.x=1-p.x
	return (box.position+box.size*p).round()

func _draw() -> void:
	if not is_instance_valid(actor): return
	var reduced := quiet()
	if pattern>=0 and age<span and is_instance_valid(shape):
		var box := _rect()
		var t := clampf(age/span,0,1)
		# Emphasize the moving needle eye, not a filled wedge masking enemies.
		var head := lerpf(.19,1.0,sin(t*PI*.5))
		var tail := maxf(0, head-lerpf(.23,.78,sin(t*PI))* (0.65 if reduced else 1.0))
		var n := 8 if reduced else 15
		var pts := PackedVector2Array()
		for i in n+1: pts.append(_path(lerpf(tail,head,float(i)/n),box))
		var hot := pattern>=4
		var silk := GOLD if hot else SILK
		var alpha := clampf((1-t)*4,.0,1.0)
		draw_polyline(pts,Color(INK,alpha),3.0 if not reduced else 2.0)
		draw_polyline(pts,Color(silk,alpha),1)
		if not reduced:
			for i in range(2,n-1):
				var tangent := (pts[i+1]-pts[i-1]).normalized()
				var d := tangent.orthogonal()*sin(float(i)/n*PI)*(3.0 if hot else 1.5)
				draw_line((pts[i-1]+d).round(),(pts[i]+d).round(),Color(VERMILION if hot else HEM,alpha*.94),1)
			var tip := pts[-1]
			draw_line(pts[n-2],tip,Color(NEEDLE,alpha),2)
			if tip.distance_squared_to(pts[n-2])>0.2:
				draw_rect(Rect2(tip,Vector2(2,1)),Color(NEEDLE,alpha))
	for f in impacts: _draw_impact(f,reduced)

func _draw_impact(f: Dictionary,reduced: bool) -> void:
	var at: Vector2 = f.at
	var u: float = f.age/f.life
	var ease_u := 1-pow(1-u,2)
	var alpha := minf(1,(1-u)*2.0)
	var direction: int = f.side
	var heavy: bool = f.kind=="heavy"
	var broken: bool = f.kind=="break"
	var col := VERMILION if broken else GOLD if heavy else SILK
	var size := (5.0 if broken else 4.0 if heavy else 2.5)*(1.0-.45*u)
	# Small lockstitch on contact; when armor splits, the two halves pull apart.
	for j in [-1,1]:
		var center := at + Vector2(j*(2+ease_u*7) if broken else 0,0)
		var p := center+Vector2(0,-size)
		var q := center+Vector2(j*size,0)
		var s := center+Vector2(0,size)
		draw_polyline(PackedVector2Array([p.round(),q.round(),s.round()]),Color(INK,alpha),3)
		draw_polyline(PackedVector2Array([p.round(),q.round(),s.round()]),Color(col,alpha),1)
	if reduced: return
	var count := 12 if broken else 8 if heavy else 5
	var reach := 22.0 if broken else 15.0 if heavy else 10.0
	for i in count:
		var angle := TAU*float(i)/count+.37
		var v := Vector2(cos(angle)*direction,sin(angle)*.78)
		var bias := Vector2(direction*(0 if broken else .32),-.07)
		var tip := at+(v+bias)*(3+ease_u*reach*(.72+.28*(i%2)))+Vector2(0,u*u*5)
		var base := tip-v*(1+(1-u)*(5 if broken or heavy else 3))
		draw_line(base.round(),tip.round(),Color(NEEDLE if i%3==0 else col,alpha),1)
