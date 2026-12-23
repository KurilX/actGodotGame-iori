extends Node2D
## A hanging stitch: an outlined V reads by shape even without colour. Stone
## keeps its continuous, unbroken edge. Coordinates are native game pixels.
static func draw_on(canvas: CanvasItem, at: Vector2, tint: Color) -> void:
	var p := at.round()
	var points := PackedVector2Array([p+Vector2(-4,0),p+Vector2(0,4),p+Vector2(4,0)])
	canvas.draw_polyline(points,Color("#1c1728"),3,false)
	canvas.draw_polyline(points,tint.lerp(Color("#fff0cf"),.48),1,false)

func _draw() -> void:
	draw_on(self,Vector2.ZERO,Color("#87c5bc"))
