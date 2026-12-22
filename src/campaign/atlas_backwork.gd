extends Node2D
## Retaining walls, suspended structures and silhouettes sit *behind* the bright rims
## of the real colliders. Drawn once in world space; no per-frame particle nodes.
var stage
func _draw() -> void:
	var pale: Color = stage.mid.lerp(stage.light,.32)
	var ink: Color = stage.dark.lerp(stage.mid,.36)
	var wash := Color(ink,.64)
	var trace := Color(pale,.42)
	var count := 0
	for s in stage.blueprint.ledges:
		if int(s[3])!=3: continue
		count+=1
		if count%2!=stage.room%2: continue
		var x := float(s[0])+float(s[2])*.5
		var y := float(s[1])+6
		var floor_y: float = stage.ground(x)
		var crown := Vector2(x,y)
		var foot := Vector2(x,floor_y)
		match stage.zone:
			0,2,8:
				# A moon gate / furnace stack / library vault. All share a masonry footing.
				var half: float = [34,0,25,0,0,0,0,0,40][stage.zone]
				draw_rect(Rect2(foot.x-half-4,y,7,floor_y-y),wash)
				draw_rect(Rect2(foot.x+half-3,y,7,floor_y-y),wash)
				draw_arc(crown+Vector2(0,half+6),half,PI,TAU,23,trace,4)
				if stage.zone==2:
					for i in 3:
						draw_line(crown+Vector2(-half,14+i*15),crown+Vector2(half,14+i*15),trace,2)
				if stage.zone==8:
					for j in 4: draw_rect(Rect2(x-half+5+j*13,y+8,5,19+j%2*9),trace)
			1,6:
				var stem := PackedVector2Array([foot,foot.lerp(crown,.32)+Vector2(-17,0),foot.lerp(crown,.68)+Vector2(15,0),crown])
				draw_polyline(stem,wash,8)
				for side in [-1,1]:
					var mid := foot.lerp(crown,.58)
					var tip := mid+Vector2(28*side,-26)
					draw_line(mid,tip,trace,3)
					if stage.zone==1: draw_arc(tip,12,PI,TAU,12,trace,4)
					else: draw_colored_polygon(PackedVector2Array([tip,tip+Vector2(13,-9),tip+Vector2(8,3)]),trace)
			3,5,9:
				var shoulder := foot.lerp(crown,.72)
				var vertices := PackedVector2Array([foot-Vector2(28,0),shoulder-Vector2(16,0),crown,shoulder+Vector2(15,10),foot+Vector2(25,0)])
				draw_colored_polygon(vertices,wash)
				draw_line(crown,foot+Vector2(8,0),trace,2)
				if stage.zone==5: draw_line(shoulder-Vector2(16,0),shoulder+Vector2(14,6),trace,3)
				if stage.zone==9: draw_line(crown,shoulder+Vector2(15,10),trace,4)
			4,7:
				for side in [-1,1]:
					var rope := PackedVector2Array([crown+Vector2(33*side,0),crown+Vector2(19*side,16),crown+Vector2(4*side,27)])
					draw_polyline(rope,trace,2)
				if stage.zone==4: draw_rect(Rect2(x-5,y+27,10,11),wash)
				else: draw_colored_polygon(PackedVector2Array([crown+Vector2(0,27),crown+Vector2(-19,33),crown+Vector2(-3,48)]),wash)
			10,11:
				var c := crown+Vector2(0,31)
				draw_line(crown,c,trace,2)
				draw_arc(c,20,0,TAU,24,wash,4)
				if stage.zone==10:
					for j in 8: draw_line(c+Vector2.RIGHT.rotated(j*TAU/8)*15,c+Vector2.RIGHT.rotated(j*TAU/8)*21,trace,2)
					draw_line(c,c+Vector2(6,-13),trace,2)
				else:
					for j in 5: draw_line(c+Vector2(-15+j*6,-9),c+Vector2(10-j*5,15),trace,1)
