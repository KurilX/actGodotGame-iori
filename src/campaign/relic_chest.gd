extends Node2D
const Relics := preload("res://src/campaign/relic_book.gd")
const Copper := preload("res://src/ui/copper_ui.gd")
const CLOSED := preload("res://art/villages/chest_closed.png")
const OPEN := preload("res://art/villages/chest_open.png")
var key := ""
var opened := false
var rim := Copper.GOLD

func place(room: Node) -> void:
	key = Relics.chest_key(room.zone,room.room)
	var pts: Array = room.blueprint.spawn_points
	var index := mini(1,pts.size()-1) if room.room==0 else maxi(0,int(pts.size()/2))
	var sign_x: float = preload("res://src/campaign/village.gd").sign_x(room.zone,room.room)
	if sign_x>=0 and absf(room.point(index).x-sign_x)<70:
		for i in pts.size():
			if absf(room.point(i).x-sign_x)>=70 and room.point(i).x>=sign_x+70:
				index = i
				break
	var pt: Vector2 = room.point(index)
	position = Vector2(pt.x,room.ground(pt.x,pt.y))
	z_index = 8
	texture_filter=CanvasItem.TEXTURE_FILTER_NEAREST
	rim = Color(Relics.ITEMS[Relics.SPECIAL[key]].ink) if Relics.SPECIAL.has(key) else Copper.GOLD
	queue_redraw()

func can_open(p: CharacterBody2D) -> bool:
	return not opened and p.is_on_floor() and absf(p.position.x-position.x)<=29.0 and absf(p.position.y-position.y)<=15.0

func _draw() -> void:
	# Stable deck anchor. The angled lid and hinges stay visible beneath the
	# character; the internal lining is dark and the quest glint only persists shut.
	draw_colored_polygon(PackedVector2Array([Vector2(-17,-2),Vector2(-13,-4),Vector2(14,-4),Vector2(18,-1),Vector2(12,2),Vector2(-13,2)]),Color("#14172a",.63))
	draw_texture(OPEN if opened else CLOSED,Vector2(-19,-32))
	if not opened:
		draw_rect(Rect2(-8,-19,3,1),Color(rim,.85))
		draw_rect(Rect2(0,-19,4,1),Color(rim,.84))
		var glint:=Vector2(0,-28)
		draw_circle(glint,6.,Color(rim,.10))
		draw_line(glint-Vector2(3,0),glint+Vector2(3,0),Color(rim,.77))
		draw_line(glint-Vector2(0,3),glint+Vector2(0,3),rim.lightened(.28))
