extends Node2D
## The lift has a real moving collision surface. The tide uses the same sampled
## waterline for its visual and test. Warning and contact are separate phases.
signal tide_contact
var kind:="lift"
var player:CharacterBody2D
var clock:=0.0
var lift:AnimatableBody2D
var hit_cycle:=-1
var raised:=false
const PERIOD:=5.2
const X0:=156.
const X1:=665.
func _ready()->void:
	z_index=1
	if kind=="lift":
		lift=AnimatableBody2D.new();lift.name="钟槌升降台";lift.sync_to_physics=false
		var body:=CollisionShape2D.new();var shape:=RectangleShape2D.new();shape.size=Vector2(80,8)
		body.shape=shape;body.one_way_collision=true;body.position=Vector2(0,4)
		lift.add_child(body);lift.position=lift_at(0.);add_child(lift)

static func lift_at(t:float)->Vector2:
	# Dwell at both docks; slower midpoint transit than the player's jump speed.
	var p:=fposmod(t,6.)
	var b:=0. if p<1. else smoothstep(1.,3.,p) if p<3. else 1. if p<4. else 1.-smoothstep(4.,6.,p)
	return Vector2(365.,lerpf(213.,110.,b))

static func tide_height(t:float)->float:
	var p:=fposmod(t,PERIOD)
	if p<2.0:return 0.0
	if p<2.8:return lerpf(0.,30.,smoothstep(2.,2.8,p))
	if p<3.9:return 30.
	return lerpf(30.,0.,smoothstep(3.9,4.7,p))

func _physics_process(dt:float)->void:
	clock+=dt
	if kind=="lift":
		lift.position=lift_at(clock)
	elif is_instance_valid(player):
		var h:=0. if raised else tide_height(clock);var cycle:=floori(clock/PERIOD)
		var p:=to_local(player.global_position)
		if h>3.0 and p.x>X0 and p.x<X1 and p.y>=228.-h+1. and p.y<=241. and hit_cycle!=cycle and not player.is_invulnerable():
			hit_cycle=cycle;player.take_damage(1,p.x-1.);tide_contact.emit()
	queue_redraw()

func _draw()->void:
	if kind=="lift":
		var at:=lift_at(clock).round()
		for x in [337,393]:
			draw_line(Vector2(x,2),Vector2(x,at.y),Color("504158"),2)
			for y in range(5,int(at.y),9):
				draw_rect(Rect2(x-2,y,4,5),Color("87756e"),false,1)
		draw_rect(Rect2(at-Vector2(42,0),Vector2(84,7)),Color("282437"))
		draw_rect(Rect2(at-Vector2(40,0),Vector2(80,2)),Color("e5bf87"))
		for k in 9:draw_rect(Rect2(at.x-38+k*9,at.y+3,5,2),Color("795854"))
		draw_line(at+Vector2(-35,7),at+Vector2(-18,13),Color("9b7369"),2)
		draw_line(at+Vector2(35,7),at+Vector2(18,13),Color("9b7369"),2)
	else:
		var h:=0. if raised else tide_height(clock);var p:=fposmod(clock,PERIOD);var y:=roundf(228.-h)
		if not raised and p>=1.0 and p<2.0:
			for x in range(160,665,14):
				var v:=roundf(fposmod(clock*19.+x,7.))
				draw_rect(Rect2(x,225.-v,2,3),Color("e6aa87"))
		if h>0.:
			draw_rect(Rect2(X0,y,X1-X0,h),Color("853749b8"))
			for x in range(156,665,7):
				var offset:=roundf(sin(x*.081+clock*4.))
				draw_rect(Rect2(x,y+offset,7,2),Color("ee947d"))
				if x%3==0:draw_rect(Rect2(x+2,y+4,4,1),Color("ab596e"))