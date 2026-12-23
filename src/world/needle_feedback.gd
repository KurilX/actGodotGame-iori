extends Node2D
## Presentation only. The attack controller owns time, target selection and damage.
## Trails read its actual rectangle at draw time; impacts stay pinned to world space.
const Loom := preload("res://src/world/combat_loom.gd")
var highlights: Node2D
var accents: Array[Dictionary] = []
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
	p.parried.connect(_reflect)
	p.damaged.connect(_wounded)
	highlights = Loom.add_emission(self)
	p.attack_segment_done.connect(_swing_done)
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST

func _reflect(projectile: Node) -> void:
	if is_instance_valid(projectile) and projectile is Node2D:
		accent("parry",to_local(projectile.global_position),.29)

func _wounded(_damage: int) -> void:
	accent("wound",to_local(actor.global_position)-Vector2(0,20),.34)

func accent(key: String,pt: Vector2,lifetime: float) -> void:
	if accents.size()>=2: accents.pop_front()
	accents.append({"kind":key,"at":pt.round(),"age":0.0,"life":lifetime,"side":actor.facing})
	queue_redraw()
	highlights.queue_redraw()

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
	if age>=span and impacts.is_empty() and accents.is_empty(): return
	for i in range(accents.size()-1,-1,-1):
		accents[i].age += delta
		if accents[i].age>=accents[i].life: accents.remove_at(i)
	highlights.queue_redraw()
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
		# Draw a tapered terraced edge behind the needle. Negative space through
		# the body reads as a hooked bobbin instead of an opaque full arc.
		if not reduced:
			for i in range(1,n):
				if pts[i-1]==pts[i]: continue
				var normal := (pts[i]-pts[i-1]).normalized().orthogonal()
				var arc := sin(PI*float(i)/n)
				var width := (5.5 if hot else 2.75)*arc
				if hot or i%4!=0:
					draw_line((pts[i-1]+normal*width).round(),(pts[i]+normal*width).round(),Color(VERMILION if hot else HEM,(1.0-t)*.86),2)
				if hot and i%4==2:
					draw_line((pts[i]+normal*2).round(),(pts[i]+normal*(width+1)).round(),Color(GOLD,(1.0-t)*.9),1)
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
	draw_loom(false)

func draw_loom(emission: bool) -> void:
	if not is_instance_valid(actor): return
	var reduced := quiet()
	if emission and reduced: return
	var canvas: Node2D = highlights if emission else self
	for f in impacts:
		Loom.stamp(canvas,f.kind,f.age/f.life,f.at,f.side,Color.WHITE,emission,reduced)
	for f in accents:
		Loom.stamp(canvas,f.kind,f.age/f.life,f.at,f.side,Color.WHITE,emission,reduced)
