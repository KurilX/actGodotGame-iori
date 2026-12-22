extends SceneTree
## Opens real rooms from the game bootstrap at normal play zoom. Vastly smaller than an
## editor export; no computer desktop frames, private saves or speculative mockups.
var game
var picks: Array=[["roof",0],["east",0],["seam2",0],["roof",0],["gallery",0],["seam1",0],
	["roof",0],["roof",0],["gallery",1],["seam1",0],["roof",0],["seam2",0]]
func _initialize() -> void: capture.call_deferred()
func capture() -> void:
	var out:=OS.get_environment("HOLLOW_CAPTURE_DIR")
	if out.is_empty():out=ProjectSettings.globalize_path("res://.godot/material-snaps")
	DirAccess.make_dir_recursive_absolute(out)
	root.min_size=Vector2i.ZERO
	root.size=Vector2i(960,540)
	game=preload("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game)
	game.preview=true
	var args:=OS.get_cmdline_user_args()
	var cells: Array=[0,2] if "--sample" in args else range(12)
	for z in cells:
		var room: int=picks[z][1]
		game._campaign_room(z,room)
		var s=game._room
		s.travel.disconnect(game._go)
		s.set_physics_process(false)
		s.time=36.0
		s.machine.set_physics_process(false)
		for e in get_nodes_in_group("enemy"): e.set_physics_process(false)
		s.player.position=s.anchor(picks[z][0])-Vector2(0,1)
		s.player._invuln=0
		s.eye.reset_smoothing()
		game.journal.hint_t=0
		game.journal.fade=0
		game.journal.msg_t=0
		for i in 72:await physics_frame
		await RenderingServer.frame_post_draw
		var pic:=root.get_texture().get_image()
		if pic.is_empty() or pic.save_png(out.path_join("iorimaterial-%02d.png"%(z+1)))!=OK:
			quit(1);return
		print("MATERIAL NATIVE ",z+1," ",pic.get_size()," draw calls=",Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME))
	if not "--sample" in args:
		root.size=Vector2i(640,480)
		for i in 24:await process_frame
		await RenderingServer.frame_post_draw
		var narrow:=root.get_texture().get_image()
		narrow.save_png(out.path_join("iorimaterial-narrow.png"))
		print("MATERIAL NARROW ",narrow.get_size())
	game.audio.shutdown();game.queue_free()
	for i in 10:
		OS.delay_msec(10)
		await process_frame
	quit()
