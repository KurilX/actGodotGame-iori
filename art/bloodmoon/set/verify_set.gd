extends SceneTree
## Isolated rendered-view audit of all architecture and actual collision surfaces.
## Does not modify saves, compile or open the editor. Run with a rendering display.
const SetArt=preload("res://src/bloodmoon/region_set.gd")
const Rooms=preload("res://src/bloodmoon/region_book.gd")
const QA="res://.godot/bloodmoon-render"
func _initialize():
	call_deferred("render")
func render():
	var through_stdout:bool="--png-stdout" in OS.get_cmdline_user_args()
	if not through_stdout:DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(QA))
	root.size=Vector2i(480,270)
	root.content_scale_size=Vector2i(480,270)
	var ss:=SubViewport.new()
	ss.size=Vector2i(480,270);ss.own_world_3d=true
	ss.render_target_update_mode=SubViewport.UPDATE_ALWAYS
	root.add_child(ss)
	var sheet:=Image.create_empty(4*480,4*270,false,Image.FORMAT_RGB8)
	var errors:=0
	var checks:=0
	for i in 16:
		var stage:=SetArt.new();stage.room_id=i
		stage.bounds=Rect2(0,0,Rooms.WIDTH[i],270);stage.platforms=Rooms.platforms(i)
		ss.add_child(stage)
		var c:=Camera2D.new()
		c.position=Vector2([240,378,360,496,362,375,457,395,535,411,400,454,371,360,410,240][i],135)
		stage.add_child(c);c.make_current();c.reset_smoothing()
		await process_frame
		await RenderingServer.frame_post_draw
		await process_frame
		await RenderingServer.frame_post_draw
		if (i<15 and stage.plates.size()!=3) or (i==15 and not stage.cathedral_ready): errors+=1
		else: checks+=1
		var frame:=ss.get_texture().get_image()
		if frame==null or frame.is_empty() or frame.get_width()!=480:
			push_error("No renderer image for %s"%Rooms.NAMES[i]);quit(3);return
		frame.convert(Image.FORMAT_RGB8)
		var colors:Dictionary={}
		for yy in range(0,258,2):
			for xx in range(0,480,2):colors[frame.get_pixel(xx,yy).to_rgba32()]=1
		if colors.size()<50:errors+=1
		else:checks+=1
		var out=QA+"/room-%02d.png"%i
		if not through_stdout and frame.save_png(ProjectSettings.globalize_path(out))!=OK:errors+=1
		sheet.blit_rect(frame,Rect2i(0,0,480,270),Vector2i(i%4*480,floori(i/4.0)*270))
		print("%02d %s native=%dx%d palette=%d "%[i,Rooms.NAMES[i],frame.get_width(),frame.get_height(),colors.size()])
		stage.free()
	if through_stdout:
		var payload:=Marshalls.raw_to_base64(sheet.save_png_to_buffer())
		for off in range(0,payload.length(),4096):print("SET_PNG:"+payload.substr(off,4096))
	elif sheet.save_png(ProjectSettings.globalize_path(QA+"/sixteen-areas.png"))!=OK:errors+=1
	print("BLOODMOON_SET checked=%d errors=%d"%[checks,errors])
	quit(0 if errors==0 else 1)