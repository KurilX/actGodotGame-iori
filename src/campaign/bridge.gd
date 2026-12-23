extends StaticBody2D
## One-way silk cast by an aerial jump. It frays before dissolving.
var remaining := 1.34
var span := 58.0
var color := Color("#6bfdec")

func _ready() -> void:
	collision_layer = 1
	collision_mask = 0
	z_index = 2
	var shape := CollisionShape2D.new()
	var box := RectangleShape2D.new()
	box.size = Vector2(span,4)
	shape.shape = box
	shape.one_way_collision = true
	shape.position.y = 2
	add_child(shape)

func _physics_process(delta: float) -> void:
	remaining -= delta
	if remaining<=0: queue_free()
	queue_redraw()

func _draw() -> void:
	var col := color if remaining>0.36 else Color("#ffbe7c")
	draw_line(Vector2(-span/2,0),Vector2(span/2,0),col,2)
	for i in 12:
		var x := (i/11.0-0.5)*span
		draw_line(Vector2(x,0),Vector2(x+2,4+roundf(sin(i+remaining*11)*2)),Color(col,0.65),1)
	preload("res://src/ui/drop_mark.gd").draw_on(self,Vector2(0,4),col)
	for dir in [-1,1]:
		draw_circle(Vector2(dir*span/2,0),3,col)
		draw_circle(Vector2(dir*span/2,0),1,Color.WHITE)
