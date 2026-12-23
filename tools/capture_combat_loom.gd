extends SceneTree
## Deterministic real-rendered stage stills of move beats. These are staged
## camera captures, not evidence that a player cleared the encounter.
func _initialize() -> void: go.call_deferred()
func wait_ticks(n: int) -> void:
	for i in n: await physics_frame
func go() -> void:
	var game = preload("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game)
	game.preview = true
	await wait_ticks(3)
	var out := OS.get_environment("IORI_FX_CAPTURES")
	if out.is_empty():
		printerr("Set IORI_FX_CAPTURES to a scratch folder."); quit(2); return
	DirAccess.make_dir_recursive_absolute(out)
	game._campaign_room(0,0)
	var training=game._room
	var hero=training.player
	for other in get_nodes_in_group("enemy"): other.set_physics_process(false)
	hero.facing=1
	await wait_ticks(120)
	Input.action_press("attack")
	for tick in 12:
		await physics_frame
		if hero._parry_window>0: break
	var bolt=preload("res://src/enemies/projectile.gd").new()
	training.add_child(bolt)
	bolt.spawn(hero.position+Vector2(22,-24),Vector2.LEFT,{"speed":20,"reflectable":true})
	if not bolt.is_reflected(): hero.try_parry_incoming(bolt)
	Input.action_release("attack")
	if not bolt.is_reflected(): printerr("Real reflection failed"); quit(1); return
	await wait_ticks(6)
	await snap(out,"06-parry")
	await wait_ticks(90)
	var hearts: int=hero.get_hearts()
	hero.take_damage(1,hero.position.x-22)
	if hero.get_hearts()>=hearts: printerr("Cannot stage wound"); quit(1); return
	await wait_ticks(6)
	await snap(out,"07-wound")
	for zone in 12:
		game._campaign_room(zone,3)
		var stage = game._room
		var b = stage.boss
		var p = stage.player
		if game.journal.page!="": game.journal.close()
		b.set_physics_process(false)
		p.position = b.position - Vector2(57,0)
		p.facing = 1
		p.set_physics_process(false)
		stage.eye.reset_smoothing()
		b.facing = -1
		await wait_ticks(110) # let the real campaign transition clear before capture
		b._start_move(["突","跃","震","波","扇","扫"][zone%6])
		b.timer = b.wind * 0.28
		b._physics_process(0.0)
		await wait_ticks(8)
		await snap(out,"boss-%02d-tell"%zone)
		b._fire()
		b.timer = b.length * 0.60
		b._physics_process(0.0)
		await wait_ticks(2)
		await snap(out,"boss-%02d-strike"%zone)
		b._start_move("绝")
		b.timer = b.wind*.34
		b._physics_process(0.0)
		await wait_ticks(2)
		await snap(out,"boss-%02d-signature"%zone)
	game.audio.shutdown()
	game.queue_free()
	await wait_ticks(5)
	print("Rendered 38 player / boss stage captures")
	quit()
func snap(out: String,key: String) -> void:
	await RenderingServer.frame_post_draw
	var im := root.get_texture().get_image()
	if im==null or im.is_empty() or im.save_png(out.path_join(key+".png"))!=OK:
		printerr("capture failed: ",key); quit(1)
