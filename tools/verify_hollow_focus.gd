extends SceneTree
## Fast genuine input smoke for the opening route. Never rewrites the player transform.
func _initialize() -> void: run.call_deferred()
func run() -> void:
	var game=preload("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game)
	game.preview=true
	game._campaign_room(0,0)
	var s=game._room
	s.set_physics_process(false)
	s.machine.set_physics_process(false)
	for d in s.machine.decks: d.collision_layer=0
	for n in get_nodes_in_group("enemy"): n.set_physics_process(false)
	var ok: bool=await preload("res://tools/hollow_probe.gd").route(s,s.geometry.probe[0])
	print("PASS" if ok else "FAIL"," first room player-input crossing")
	game.audio.shutdown();game.queue_free()
	for i in 10:
		OS.delay_msec(10)
		await process_frame
	quit(0 if ok else 1)
