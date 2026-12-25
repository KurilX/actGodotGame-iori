extends RefCounted
## Seven small shared atlases rather than hundreds of 300px textures.
const Moves = preload("res://src/player/needle_routes.gd")
const PAGES = [preload("res://art/characters/ori/needle_forms/forms_0.png"),
	preload("res://art/characters/ori/needle_forms/forms_1.png"),preload("res://art/characters/ori/needle_forms/forms_2.png"),
	preload("res://art/characters/ori/needle_forms/forms_3.png"),preload("res://art/characters/ori/needle_forms/forms_4.png"),
	preload("res://art/characters/ori/needle_forms/forms_5.png"),preload("res://art/characters/ori/needle_forms/forms_6.png")]
static var cached: SpriteFrames
static func attach(original: SpriteFrames) -> SpriteFrames:
	if cached: return cached
	cached=original.duplicate(false)
	var rows: Array=Moves.all().duplicate()
	rows.append({"id":"hop"})
	for i in rows.size():
		var clip:=StringName("form_"+str(rows[i].id))
		cached.add_animation(clip)
		cached.set_animation_loop(clip,false)
		for j in 6:
			var tex:=AtlasTexture.new()
			tex.atlas=PAGES[int(i/10)]
			tex.region=Rect2(j*100,(i%10)*100,100,100)
			cached.add_frame(clip,tex)
	return cached
