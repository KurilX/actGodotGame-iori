extends Node2D
## Delayed, ground-anchored attack. The outlined rectangle is the exact hit area.
var box: Rect2
var delay := 0.6
var duration := 0.19
var age := 0.0
var player: Node2D
var color: Color
var source: Node
var held := false
var struck := false
var repeats := false

func _physics_process(delta: float) -> void:
	if not is_instance_valid(source) or not is_instance_valid(player):
		queue_free()
		return
	if held:
		age = minf(delay-0.001,age+delta)
		queue_redraw()
		return
	age += delta
	if age >= delay+duration:
		if not repeats:
			queue_free()
			return
		age = -1.6
		struck = false
	if age>=delay and not struck and box.intersects(Rect2(player.global_position-Vector2(10,38),Vector2(20,38))):
		struck = true
		if not player.try_perfect_dodge():
			player.take_damage(1,box.get_center().x)
	queue_redraw()

func _draw() -> void:
	var foot := Vector2(box.position.x,box.end.y)
	if repeats:
		draw_rect(Rect2(foot,Vector2(box.size.x,3)),color)
	if age<0: return
	if age<delay:
		var progress := age/delay
		draw_rect(box,Color(1,0.2,0.25,0.08+progress*0.14))
		draw_rect(box,Color("#ff7881"),false,1)
		draw_rect(Rect2(foot-Vector2(0,3),Vector2(box.size.x*progress,3)),Color("#ffdf8e"))
		var c := Vector2(box.get_center().x,box.position.y-3)
		draw_colored_polygon(PackedVector2Array([c+Vector2(-4,-4),c+Vector2(4,-4),c]),Color("#ff7274"))
		return
	var alpha := 1.0-(age-delay)/duration
	draw_rect(box,Color(color,0.58*alpha))
	for i in range(0,int(box.size.x),7):
		var x := foot+Vector2(i,0)
		draw_line(x,x-Vector2(0,box.size.y*(1.0-0.25*sin(i))),Color(Color.WHITE,alpha),3.0)
