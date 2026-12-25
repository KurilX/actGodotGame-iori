extends Node2D
## A permanent physical landmark in the first campaign room, independent of save age.
var font:Font=preload("res://src/ui/village_shop.gd").get_font()
func _draw()->void:
	draw_colored_polygon(PackedVector2Array([Vector2(-20,0),Vector2(-20,-44),Vector2(0,-65),Vector2(20,-44),Vector2(20,0)]),Color("242432"))
	for dx in [-1,1]:
		draw_line(Vector2(dx*20,0),Vector2(dx*20,-44),Color("80717b"),4)
		draw_line(Vector2(dx*20,-44),Vector2(0,-65),Color("998085"),4)
		draw_rect(Rect2(dx*21-3,-19,6,2),Color("e7b987"))
	draw_arc(Vector2(0,-43),8,0,TAU,16,Color("c7667b"),2)
	draw_circle(Vector2(3,-45),5,Color("733853"))
	draw_string(font,Vector2(-35,-71),"血月回廊",HORIZONTAL_ALIGNMENT_CENTER,70,11,Color("eed2af"))