extends SceneTree
func _initialize()->void:
	var at:="res://.godot/village-pass/svg/"
	for f in DirAccess.get_files_at(at):
		if not f.ends_with(".svg"):continue
		var im:=Image.new()
		var error:=im.load_svg_from_string(FileAccess.get_file_as_string(at+f))
		if error!=OK:
			printerr("BAD "+f);quit(2);return
		var raw:=im.get_data()
		if im.get_format()!=Image.FORMAT_RGBA8:
			im.convert(Image.FORMAT_RGBA8)
			raw=im.get_data()
		print("TEX "+f.get_basename()+" "+str(im.get_width())+" "+str(im.get_height())+" "+Marshalls.raw_to_base64(im.save_png_to_buffer())+" "+Marshalls.raw_to_base64(im.save_webp_to_buffer(true)))
	quit()