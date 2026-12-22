extends SceneTree
## Developer-only, reproducible in-engine comparisons. Positions the real
## campaign actors together and spells out the held action/time, without
## substituting a mock renderer. No private desktop screenshots or saves.
var game
var out: String
var visuals := [0,2,9]
func _initialize() -> void: run.call_deferred()
func snap(name: String) -> void:
	await process_frame
	await RenderingServer.frame_post_draw
	var pic := root.get_texture().get_image()
	if not pic or pic.is_empty() or pic.save_png(out.path_join(name+".png"))!=OK:
		printerr("FAIL no image ",name); quit(1);return
	print("CAPTURE ",name," ",pic.get_size())
func pose(actor, action: String, state: String) -> void:
	actor.frozen=0
	actor.velocity=Vector2.ZERO
	actor.time=0
	actor._start_move(action)
	if state=="rest":
		actor.beat=actor.Beat.REST
		actor.timer=.70
	elif state=="impact":
		actor._fire()
		actor.timer=actor.length*0.48
	else: actor.timer=actor.wind*0.62
	actor._physics_process(0.0)
func run() -> void:
	out=OS.get_environment("IORI_FOE_CAPTURE")
	if out.is_empty(): quit(2);return
	DirAccess.make_dir_recursive_absolute(out)
	root.min_size=Vector2i.ZERO
	root.size=Vector2i(960,540)
	game=preload("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game);game.preview=true
	for z in visuals:
		game._campaign_room(z,3)
		var stage=game._room
		stage.travel.disconnect(game._go)
		stage.set_physics_process(false)
		stage.machine.set_physics_process(false)
		var b=stage.boss
		var p=stage.player
		var role: int = {0:0,2:2,9:1}[z]
		var mob=stage._spawn(role,4)
		var at: Vector2 = b.position
		var g: float = stage.ground(at.x,at.y)
		p.position=Vector2(at.x-42,g-1)
		p.facing=1
		p._invuln=20
		p.set_physics_process(false)
		p.get_node("Visual/AnimatedSprite2D").pause()
		stage.eye.position_smoothing_enabled=false
		stage.eye.shake(0,0)
		stage.eye.reset_smoothing()
		stage.eye.force_update_scroll()
		b.set_physics_process(false);mob.set_physics_process(false)
		for child in stage.get_children():
			if child is Camera2D: child.reset_smoothing()
		game.journal.hint_t=0; game.journal.fade=0; game.journal.msg_t=0
		for k in 8: await process_frame
		for state in ["tell","impact","rest"]:
			b.position=Vector2(at.x+60,g)
			mob.position=Vector2(at.x-150,g-(38 if role==1 else 0))
			pose(b,["rake","brace","glide"][visuals.find(z)],state)
			pose(mob,["vault","brace","glide"][visuals.find(z)],state)
			game.journal.msg_t=0
			await snap("z%02d-%s"%[z,state])
	game.audio.shutdown();game.queue_free()
	for i in 6:
		OS.delay_msec(10);await process_frame
	quit()
