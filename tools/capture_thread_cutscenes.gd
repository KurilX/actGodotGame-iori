extends SceneTree
## Render representative frames from the actual journal; no writes to the save slot.
func _initialize() -> void:
	run.call_deferred()

func snap(file: String) -> void:
	for i in 4: await process_frame
	await RenderingServer.frame_post_draw
	var image := root.get_texture().get_image()
	if image==null or image.is_empty() or image.save_png(file)!=OK:
		printerr("CAPTURE FAILED: ",file)
		quit(1)
		return
	print("capture ",file," ",image.get_size())

func run() -> void:
	var directory := ProjectSettings.globalize_path("res://.godot/cutscene-qa")
	DirAccess.make_dir_recursive_absolute(directory)
	var game = preload("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game)
	game.preview = true
	for sample in [[0,0,"story",0,"01-moon"],[2,3,"duel_intro",1,"02-smith"],[8,2,"memory",0,"03-memory"],[11,3,"ending",1,"04-home"]]:
		game._campaign_room(sample[0],sample[1])
		if sample[2]=="ending": game.trials = 4095
		var journal = game.journal
		journal.open(sample[2])
		if sample[3]==1: journal._next_shot()
		journal.reel.elapsed = 2.15
		await snap(directory.path_join(str(sample[4])+".png"))
	game._enter_menu()
	game.audio.shutdown()
	game.queue_free()
	for i in 12: await process_frame
	quit()
