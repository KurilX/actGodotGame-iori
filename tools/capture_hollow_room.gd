extends SceneTree
## Render stage geometry, native Godot materials and actors. No desktop capture or artist diagram.
## HOLLOW_CAPTURE_DIR selects isolated output (also allows comparison against a prior checkout).
func _initialize() -> void: run.call_deferred()
func run() -> void:
	var out:=OS.get_environment("HOLLOW_CAPTURE_DIR")
	if out.is_empty(): out=ProjectSettings.globalize_path("res://.godot/hollow-snaps")
	DirAccess.make_dir_recursive_absolute(out)
	root.min_size=Vector2i.ZERO
	root.content_scale_size=Vector2i(480,270)
	root.content_scale_mode=Window.CONTENT_SCALE_MODE_CANVAS_ITEMS
	root.size=Vector2i(1152,648)
	var book=load("res://src/campaign/book.gd")
	var modern:=int(book.atlas().version)>=2
	var tag:="new" if modern else "old"
	var ids: Array=[0] if not modern else [0,1,4,12,28,40]
	for id in ids:
		var s=load("res://src/campaign/stage.gd").new()
		s.zone=id/4
		s.room=id%4
		root.add_child(s)
		for e in get_nodes_in_group("enemy"): e.set_physics_process(false)
		var bounds: Rect2=s.terrain_bounds if modern else Rect2(0,-80,s.width,455)
		var camera:=Camera2D.new()
		camera.position=bounds.get_center()
		camera.zoom=Vector2.ONE*minf(469.0/bounds.size.x,256.0/bounds.size.y)
		root.add_child(camera)
		camera.make_current()
		for i in 8: await process_frame
		await RenderingServer.frame_post_draw
		var pic:=root.get_texture().get_image()
		if pic==null or pic.is_empty() or pic.save_png(out.path_join("%s-%02d.png"%[tag,id]))!=OK:
			quit(1); return
		print("NATIVE FRAME ",tag," ",id," ",pic.get_size())
		camera.queue_free();s.queue_free()
		for i in 3: await process_frame
	if modern:
		var game=load("res://scenes/bootstrap.tscn").instantiate()
		root.add_child(game)
		game.preview=true
		game._campaign_room(0,0)
		var room=game._room
		room.player.position=room.anchor("roof")-Vector2(0,1)
		room.eye.reset_smoothing()
		for i in 30: await physics_frame
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(out.path_join("iori-at-player-scale.png"))
		game.journal.open("route");game.journal._select("field")
		for i in 7: await process_frame
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(out.path_join("iori-in-game-field-map.png"))
		game.journal.close();game.audio.shutdown();game.queue_free()
		for i in 10: await process_frame
	quit()
