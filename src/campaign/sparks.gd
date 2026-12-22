extends Node2D

var age := 0.0
var tint: Color
var force: float
var dir: int

static func burst(parent: Node, at: Vector2, color: Color, intensity := 1.0, facing := 1) -> void:
	var spark: Node2D = load("res://src/campaign/sparks.gd").new()
	spark.position = at.round()
	spark.tint = color
	spark.force = intensity
	spark.dir = facing
	spark.z_index = 60
	parent.add_child(spark)

func _process(delta: float) -> void:
	age += delta
	if age > 0.32: queue_free()
	queue_redraw()

func _draw() -> void:
	var t := age/0.32
	var k := 1.0-t
	for i in 16:
		var v := Vector2.from_angle(2.4*i)*float(9+i%5*6)
		v.x += 10*dir
		var p := v*force*(1-k*k)+Vector2.DOWN*13*t*t
		draw_line(p.round(),(p+v*0.28*k).round(),Color(tint if i%3 else Color.WHITE,k),1 if i%3 else 2)
	if age<0.125:
		var r := (1-age/0.125)*force
		for i in 4:
			var v := Vector2.from_angle(i*PI/2-0.68*dir)
			draw_colored_polygon(PackedVector2Array([v.orthogonal()*3*r,v*r*(17 if i%2 else 32),-v.orthogonal()*3*r]),Color.WHITE)
		draw_arc(Vector2.ZERO,(1-r/force)*23*force,0,TAU,18,Color(tint,k),1.5)
