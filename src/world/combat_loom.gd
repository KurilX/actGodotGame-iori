extends RefCounted
## Hand-baked transparent color and additive plates. All sprites are 48 game
## pixels; only two shared textures and one additive CanvasItem per controller.
## This module never advances a fight, counts a hit or plays audio.
const COLOR := preload("res://art/thread/loom_fx/color.png")
const LIGHT := preload("res://art/thread/loom_fx/light.png")
const ROWS := ["light","heavy","break","parry","wound","tell_rush","tell_vault","tell_weight","tell_ground","tell_weave","tell_arc","cast_rush","cast_vault","cast_weight","cast_ground","cast_weave","cast_arc","phase","crest_00","crest_01","crest_02","crest_03","crest_04","crest_05","crest_06","crest_07","crest_08","crest_09","crest_10","crest_11"]
const CELL := 48
const FRAMES := 8

class Emission extends Node2D:
	var target: Node2D
	func _draw() -> void:
		if is_instance_valid(target): target.draw_loom(true)

static func add_emission(target: Node2D) -> Node2D:
	var n := Emission.new()
	n.target = target
	n.name = "LoomHighlights"
	var mat := CanvasItemMaterial.new()
	mat.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	n.material = mat
	n.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	target.add_child(n)
	return n

static func stamp(canvas: Node2D, key: String, age: float, anchor: Vector2, facing: int, tint: Color, glow: bool, reduced: bool) -> void:
	if reduced and glow: return
	var row := ROWS.find(key)
	if row<0: return
	# Reduced mode keeps a single readable seal and skips flying chips and light.
	var frame := 2 if reduced else clampi(floori(clampf(age,0.0,1.0)*FRAMES),0,FRAMES-1)
	var fade := 1.0
	if not key.begins_with("tell_") and not key.begins_with("crest_"): fade = clampf((1.0-age)*3.8,0.0,1.0)
	var paint := Color(tint,fade*(0.48 if glow else 1.0))
	var rect := Rect2(-CELL/2,-CELL/2,CELL,CELL)
	canvas.draw_set_transform(anchor.round(),0,Vector2(-1 if facing<0 else 1,1))
	canvas.draw_texture_rect_region(LIGHT if glow else COLOR,rect,Rect2(frame*CELL,row*CELL,CELL,CELL),paint,false,true)
	canvas.draw_set_transform(Vector2.ZERO,0,Vector2.ONE)
