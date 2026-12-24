extends Node2D
const Relics := preload("res://src/campaign/relic_book.gd")
const Copper := preload("res://src/ui/copper_ui.gd")
var key := ""
var opened := false
var rim := Copper.GOLD

func place(room: Node) -> void:
	key = Relics.chest_key(room.zone,room.room)
	# Choose an existing authored stand point, not projected coordinates in empty space.
	var pts: Array = room.blueprint.spawn_points
	var index := mini(1,pts.size()-1) if room.room==0 else maxi(0,int(pts.size()/2))
	# Never stack the first treasure prompt on either village sign.
	var sign_x: float = preload("res://src/campaign/village.gd").sign_x(room.zone,room.room)
	if sign_x>=0 and absf(room.point(index).x-sign_x)<70:
		for i in pts.size():
			if absf(room.point(i).x-sign_x)>=70 and room.point(i).x>=sign_x+70:
				index = i
				break
	var pt: Vector2 = room.point(index)
	position = Vector2(pt.x,room.ground(pt.x,pt.y))
	z_index = 8
	rim = Color(Relics.ITEMS[Relics.SPECIAL[key]].ink) if Relics.SPECIAL.has(key) else Copper.GOLD
	queue_redraw()

func can_open(p: CharacterBody2D) -> bool:
	return not opened and p.is_on_floor() and absf(p.position.x-position.x)<=29.0 and absf(p.position.y-position.y)<=15.0

func _draw() -> void:
	var body := Rect2(-9,-9,18,9)
	draw_rect(Rect2(-11,-1,22,2),Color("#393038"))
	draw_rect(body,Copper.COAL)
	draw_rect(body,Copper.EDGE,false,1)
	if opened:
		draw_rect(Rect2(-10,-17,20,7),Copper.PANEL)
		draw_rect(Rect2(-10,-17,20,7),Copper.EDGE,false,1)
		draw_rect(Rect2(-8,-8,16,3),Copper.VOID)
	else:
		draw_colored_polygon(PackedVector2Array([Vector2(-10,-9),Vector2(-7,-15),Vector2(7,-15),Vector2(10,-9)]),rim.darkened(.30))
		draw_line(Vector2(-7,-15),Vector2(7,-15),rim,1)
		draw_line(Vector2(-9,-8),Vector2(9,-8),rim,1)
		draw_rect(Rect2(-2,-10,4,5),rim)
		draw_line(Vector2(0,-22),Vector2(0,-18),rim,1)
	for x in [-6,5]: draw_rect(Rect2(x,-7,2,7),Copper.EDGE)
