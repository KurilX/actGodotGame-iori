extends RefCounted
## Exported PCKs use imported textures. A freshly checked-out desktop project may
## run from --script before its first import; allow the *same* source PNG then.
const DIR := "res://art/crimson_chapel/boss/"
static func texture(key: String) -> Texture2D:
	var file := DIR+key+".png"
	if ResourceLoader.exists(file): return load(file)
	if FileAccess.file_exists(file):
		var im:=Image.load_from_file(file)
		if im and not im.is_empty(): return ImageTexture.create_from_image(im)
	push_error("Missing chapel art: "+file)
	return null
