extends Node2D
## Structure silhouettes behind the collision rims. Long shafts guide the eye toward
## actual openings; landmarks live in traversable space, not on an imaginary ground(x).
var stage
func _draw() -> void:
	var ink: Color=stage.mid.lerp(stage.dark,.55)
	var light: Color=stage.light
	var geo: Dictionary=stage.geometry
	var cw: float=geo.cell[0]
	for c in geo.shafts:
		var x: float=(c[0]+.5)*cw
		var y: float=geo.origin[1]+(c[1]+1)*geo.cell[1]
		var width: float=minf(cw*.28,39)
		for side in [-1,1]:
			var a:=Vector2(x+side*width,y-50)
			draw_line(a,a+Vector2(0,geo.cell[1]+80),Color(ink,.8),4)
			for j in 6: draw_line(a+Vector2(0,j*35),a+Vector2(-side*7,j*35+5),Color(light,.36),2)
	# A chapter-specific anchor at the primary traversal station, large enough to read
	# against the sprite-native parallax artwork and never mistaken for solid floor.
	var p:=Vector2(stage.blueprint.stations[0][0],stage.blueprint.stations[0][1])
	var w:=Color(ink,.8)
	var rim:=Color(light,.48)
	match stage.zone:
		0:
			draw_arc(p-Vector2(0,83),32,PI,TAU,28,rim,4)
			draw_polyline(PackedVector2Array([p+Vector2(-21,-81),p+Vector2(-31,-39),p+Vector2(31,-39),p+Vector2(21,-81)]),w,7)
			draw_circle(p-Vector2(0,36),5,rim)
		1,6:
			for j in 4:
				var v:=p+Vector2(18*(-1 if j%2 else 1),-29-j*22)
				draw_line(p,v,w,5)
				draw_arc(v,18,PI,TAU,12,rim,3)
		2,5,10:
			for j in 3:
				var v:=p+Vector2(15*(j-1),-28-j*21)
				draw_arc(v,18+j*3,0,TAU,28,w,5)
				draw_line(v-Vector2(11,0).rotated(j),v+Vector2(11,0).rotated(j),rim,3)
		3,9:
			for j in 3:
				var v:=p+Vector2(19*(j-1),-25-j*7)
				var poly:=PackedVector2Array([v+Vector2(-8,3),v+Vector2(-4,-25),v+Vector2(8,-42),v+Vector2(12,-4)])
				draw_colored_polygon(poly,w); draw_line(poly[2],poly[3],rim,2)
		4,7:
			for j in 3:
				draw_arc(p-Vector2(0,24+j*19),19+j*6,PI*.12,PI*.88,20,rim,3)
		8,11:
			for j in 5:
				draw_line(p+Vector2(-29+j*10,-17),p+Vector2(11+j*6,-92),w,4)
				draw_line(p+Vector2(-22,-25-j*11),p+Vector2(26,-50-j*9),rim,2)
