extends SceneTree
## Graphical capture; native scene renderer, no desktop/window capture and no user save writes.
func _initialize() -> void: run.call_deferred()
func run() -> void:
	var out:=ProjectSettings.globalize_path("res://.godot/atlas-snaps")
	DirAccess.make_dir_recursive_absolute(out)
	root.min_size=Vector2i.ZERO
	root.size=Vector2i(960,540)
	var game=preload("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game)
	game.preview=true
	game.wins=4095
	game.trials=4095
	for pair in [[0,0],[4,1],[10,1]]:
		game._campaign_room(pair[0],pair[1])
		var s=game._room
		s.travel.disconnect(game._go)
		for enemy in get_nodes_in_group("enemy"): enemy.set_physics_process(false)
		s.player.position=s.anchor("roof")-Vector2(0,1)
		s.eye.reset_smoothing()
		for i in 135: await physics_frame
		await RenderingServer.frame_post_draw
		var pic:=root.get_texture().get_image()
		if pic==null or pic.is_empty() or pic.save_png(out.path_join("region-%02d.png"%(pair[0]+1)))!=OK:
			quit(1)
			return
		print("CAPTURE ",pair," ",pic.get_size())
	game.journal.open("route")
	for i in 4: await process_frame
	await RenderingServer.frame_post_draw
	if root.get_texture().get_image().save_png(out.path_join("journal-map.png"))!=OK:
		quit(1)
		return
	game.journal.close()
	game.audio.shutdown()
	game.queue_free()
	for i in 10: await process_frame
	quit()
