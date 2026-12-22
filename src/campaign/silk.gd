extends Node2D
## Simulated red thread tied to the heroine's waist. Doesn't move the sprite or hitbox.
const SEGMENTS := 14
var player: CharacterBody2D
var points := PackedVector2Array()
var history := PackedVector2Array()
var clock := 0.0
var was_grounded := false
var speed_y := 0.0
var dust := []
var stride := 0.0
var highlight := 0.0

func _ready() -> void:
	z_index = 8
	var pin := player.position-Vector2(1,19)
	for i in SEGMENTS:
		points.append(pin-Vector2(2*i,0))
	history = points.duplicate()
	player.hit_landed.connect(func(_t,d): highlight = 0.20 if d>=4 else 0.11)

func _physics_process(delta: float) -> void:
	clock += delta
	highlight = maxf(0,highlight-delta)
	var pin := player.position-Vector2(3*player.facing,21)
	var moving := absf(player.velocity.x)>20
	points[0] = pin
	for i in range(1,SEGMENTS):
		var p := points[i]
		var flow := Vector2(-60.0*player.facing-1.4*player.velocity.x,100*sin(i*0.38-clock*6)+64-0.55*player.velocity.y)
		points[i] += (p-history[i])*0.94+flow*delta*delta
		history[i] = p
	for j in 5:
		points[0] = pin
		for i in range(1,SEGMENTS):
			var v := points[i]-points[i-1]
			var correction := v.normalized()*(v.length()-2.8)
			if i==1:
				points[i] -= correction
			else:
				points[i] -= correction*0.5
				points[i-1] += correction*0.5
			if player.is_on_floor():
				points[i].y = minf(points[i].y,player.position.y-3)
	if moving and player.is_on_floor():
		stride += absf(player.velocity.x)*delta
		if stride>29:
			stride=0
			_puff(3)
			get_parent().sound("foot",-21)
	if not was_grounded and player.is_on_floor() and speed_y>180:
		_puff(9)
		get_parent().sound("foot",-12)
	was_grounded = player.is_on_floor()
	speed_y = player.velocity.y
	for item in dust:
		item.p += item.v*delta
		item.v.y += 126*delta
		item.age += delta
	while not dust.is_empty() and dust[0].age>0.27: dust.pop_front()
	queue_redraw()

func _puff(n: int) -> void:
	for i in n:
		var dir: int = -player.facing if n==3 else 1 if i%2 else -1
		dust.append({"p":player.position-Vector2(0,1),"v":Vector2(dir*(21+i*7),-22-4*(i%4)),"age":0.0})

func _draw() -> void:
	for item in dust:
		draw_rect(Rect2(item.p.round(),Vector2(2,1)),Color(get_parent().light,0.68-item.age*2.5))
	for i in range(1,SEGMENTS):
		var col := Color("#f73c65").lerp(Color("#ffe2aa"),highlight*4.0)
		col.a = 1.0-float(i)/19
		draw_line(points[i-1].round(),points[i].round(),col,2 if i<6 else 1)
	if highlight>0:
		draw_rect(Rect2(points[-1].round(),Vector2(2,2)),Color.WHITE)
