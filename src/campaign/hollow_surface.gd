extends RefCounted
## The same nearest-filtered atlas is shared by the three scene layers.
const ATLAS := preload("res://art/thread/hollow_materials.png")
const PERIOD := 48

static func tile(node: CanvasItem, area: Rect2, kit: int, swatch: int, tint := Color.WHITE, axis := Vector2i.ZERO) -> void:
	var x0:=floori(area.position.x)
	var y0:=floori(area.position.y)
	var x1:=floori(area.end.x)
	var y1:=floori(area.end.y)
	var y:=y0
	while y<y1:
		var v:=posmod(y+axis.y,PERIOD)
		var h:=mini(y1-y,PERIOD-v)
		var x:=x0
		while x<x1:
			var u:=posmod(x+axis.x,PERIOD)
			var w:=mini(x1-x,PERIOD-u)
			node.draw_texture_rect_region(ATLAS,Rect2(x,y,w,h),
				Rect2(swatch*PERIOD+u,kit*PERIOD+v,w,h),tint,false,false)
			x+=w
		y+=h

static func piece(node: CanvasItem, area: Rect2, kit: int, swatch: int, reverse := false) -> void:
	var vertical:=swatch==5
	var axis:=Vector2i(-floori(area.position.x) if vertical else 0, floori(-area.position.y) if not vertical else 0)
	if not reverse or not vertical:
		tile(node,area,kit,swatch,Color.WHITE,axis)
	else:
		# Side profiles reverse without flipping world-space pattern on the adjoining face.
		node.draw_set_transform(Vector2(area.end.x*2-area.size.x,0),0,Vector2(-1,1))
		tile(node,area,kit,swatch,Color.WHITE,axis)
		node.draw_set_transform(Vector2.ZERO)
