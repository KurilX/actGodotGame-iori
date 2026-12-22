extends Node2D
## A small foreground layer; body art, physics hitboxes and contact-shadow
## rendering remain independent. Direction, family and phase survive muted SFX,
## monochrome or reduced-effects mode. Never use timers here to deal damage.
static func family(move: String) -> String:
	match move:
		"突","滚","俯","闪","glide": return "rush"
		"跃","vault","咬": return "vault"
		"震","爆","刺","brace","扛": return "weight"
		"波","种","雨": return "ground"
		"扇","追","环","毒","吸","绝": return "weave"
	return "arc"

static func body_offset(f, k: float, mode: String) -> Vector2:
	var side: int = f.facing
	var size: float = 1.0 if f.boss else 0.64
	var off := Vector2.ZERO
	var group := family(f.move)
	if mode=="tell":
		var t := smoothstep(0.0,0.52,k)
		match group:
			"rush": off = Vector2(-8*t,3*t)
			"vault": off = Vector2(-4*t,5*t)
			"weight": off = Vector2(-2*t,-5*t)
			"ground": off = Vector2(-3*t,4*t)
			"weave": off = Vector2(2*t,-4*t)
			_: off = Vector2(-7*t,-3*t)
	elif mode=="strike":
		var push := 1.0-k*0.5
		match group:
			"rush": off = Vector2(8*push,1.0)
			"vault": off = Vector2(4*push,-4*push)
			"weight","ground": off = Vector2(4*push,4*push)
			"weave": off = Vector2(-3*push,-2*push)
			_: off = Vector2(7*push,-2*push)
	elif mode=="rest": off = Vector2(2*k,2*k)
	off.x *= side
	return (off*size).round()

static func pose(f) -> void:
	var mode := ""
	var k := 0.0
	if f.beat==f.Beat.TELL:
		mode = "tell"
		k = clampf(1.0-f.timer/maxf(0.01,f.wind),0,1)
		if f.motion_frames.has("coil") and k < 0.50: f.body.texture = f.motion_frames.coil
	elif f.beat==f.Beat.STRIKE:
		mode = "strike"
		k = clampf(1.0-f.timer/maxf(0.01,f.length),0,1)
		if f.motion_frames.has("follow") and k>=0.45: f.body.texture = f.motion_frames.follow
	elif f.beat==f.Beat.REST or f.beat==f.Beat.STUN:
		mode = "rest"
		k = clampf(f.timer/0.72,0,1)
		if f.motion_frames.has("recover") and f.timer>0.16: f.body.texture = f.motion_frames.recover
	if mode!="":
		f.body.position+=body_offset(f,k,mode)

func _draw() -> void:
	var f = get_parent()
	if not f or not f.body: return
	var tell: bool = f.beat==f.Beat.TELL
	var impact: bool = f.beat==f.Beat.STRIKE
	if not tell and not impact: return
	if not f.boss and not get_viewport_rect().grow(40).has_point(get_global_transform_with_canvas().origin): return
	var h: float = f.hit_height
	var side: int = f.facing
	var size := 1.0 if f.boss else 0.62
	var t := clampf(1.0-f.timer/maxf(0.01,f.wind if tell else f.length),0,1)
	var accent: Color = f.glow.lerp(Color("#ffe3ad"),0.58)
	var ink := Color("#342538")
	var core := Vector2(side*(18 if f.boss else 9),-h*0.52).round()
	var group := family(f.move)
	# A static family contour at full contrast during the tell. Never blink it
	# off. The time ring and exact melee/hazard rectangles remain in foe.gd.
	var rise := roundf((5.0+6.0*t)*size) if f.level.eye.allow_shake else 6.0*size
	var pts := PackedVector2Array()
	match group:
		"rush": pts = PackedVector2Array([Vector2(-9,-6),Vector2(5,0),Vector2(-9,6)])
		"vault": pts = PackedVector2Array([Vector2(-7,3),Vector2(-2,-5),Vector2(3,-8),Vector2(8,-4)])
		"weight": pts = PackedVector2Array([Vector2(-10,-5),Vector2(-10,2),Vector2(7,2),Vector2(7,-5)])
		"ground": pts = PackedVector2Array([Vector2(-9,3),Vector2(-4,-4),Vector2(0,3),Vector2(4,-4),Vector2(9,3)])
		"weave": pts = PackedVector2Array([Vector2(-6,0),Vector2(0,-6),Vector2(6,0),Vector2(0,6),Vector2(-6,0)])
		_: pts = PackedVector2Array([Vector2(-7,5),Vector2(-2,-3),Vector2(7,-6)])
	if tell:
		core += Vector2(side*rise,-2)
		for i in pts.size(): pts[i] = core+(pts[i]*Vector2(side*size,size)).round()
		draw_polyline(pts,ink,3)
		draw_polyline(pts,accent,1)
	elif f.level.eye.allow_shake and t < 0.76:
		var ext := (7+t*16)*size
		for i in (4 if f.boss else 2):
			var v := Vector2.from_angle(-1.17+i*0.57)*Vector2(side,1)
			draw_line((core+v*ext).round(),(core+v*(ext+(7-4*t)*size)).round(),Color(accent,0.9-t),2)
