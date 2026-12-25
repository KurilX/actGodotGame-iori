extends Node2D
## Bounded two-buffer PixelFX pool. Glyph positions are in room space and reset each tick.
const Data = preload("res://src/crimson_chapel/choreography.gd")
const ArtBank = preload("res://src/crimson_chapel/chapel_art.gd")
const LIMIT := 32
var textures := {}
var slots: Array = []
var cues: Array = []
var used := 0
var glow := CanvasItemMaterial.new()
var draw_light := true

func _ready() -> void:
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	glow.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	for key in Data.FX:
		textures[key] = [ArtBank.texture(key), ArtBank.texture(key+"_light")]

func start_frame() -> void:
	used = 0
	cues.clear()

func line_hint(a: Vector2, b: Vector2, color: Color, dashed := false, width := 1.0) -> void:
	cues.append([a,b,color,dashed,width])

func stamp(key: String, at: Vector2, u: float, size := 1.0, angle := 0.0, opacity := 1.0, behind := false) -> void:
	if used >= LIMIT or not textures.has(key): return
	if used == slots.size():
		var pair: Array[Sprite2D] = []
		for i in 2:
			var spr := Sprite2D.new()
			spr.centered = false
			spr.region_enabled = true
			spr.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
			if i: spr.material = glow
			add_child(spr)
			pair.append(spr)
		slots.append(pair)
	var m: Dictionary = Data.FX[key]
	var idx := clampi(floori(u * float(m.n)), 0, int(m.n)-1)
	var rect := Rect2((idx % int(m.cols))*int(m.w), floori(float(idx)/float(m.cols))*int(m.h),m.w,m.h)
	for layer in 2:
		var sprite: Sprite2D = slots[used][layer]
		sprite.visible = opacity > 0 and (layer == 0 or draw_light)
		sprite.texture = textures[key][layer]
		sprite.region_rect = rect
		sprite.offset = -Vector2(m.pivotX,m.pivotY)
		sprite.position = at.round()
		sprite.rotation = angle
		sprite.scale = Vector2.ONE * size
		sprite.modulate.a = clampf(opacity * (.72 if layer else 1.0),0,1)
		sprite.z_index = (-2 if behind else 1) + layer
	used += 1

func finish_frame() -> void:
	for i in range(used,slots.size()):
		for sprite in slots[i]: sprite.visible = false
	queue_redraw()

func _draw() -> void:
	for line in cues:
		if line[3]:
			draw_dashed_line(line[0],line[1],line[2],line[4],4.0,false)
		else:
			draw_line(line[0],line[1],line[2],line[4],false)
