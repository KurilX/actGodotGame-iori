extends SceneTree
## Fixed-step paired captures from the real bootstrap, actors, physical map and UI.
## Use the same script on the original revision for an honest baseline.
var game
func _initialize() -> void: capture.call_deferred()

func capture() -> void:
	var out:=OS.get_environment("IORI_LIGHT_CAPTURE")
	if out.is_empty():out=ProjectSettings.globalize_path("res://.godot/light-snaps")
	DirAccess.make_dir_recursive_absolute(out)
	seed(834)
	root.min_size=Vector2i.ZERO
	root.size=Vector2i(960,540)
	game=preload("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game)
	game.preview=true
	for spec in [[0,0,"moon"],[2,0,"copper"],[9,3,"crystal-boss"],[0,0,"narrow"]]:
		root.size=Vector2i(640,480) if spec[2]=="narrow" else Vector2i(960,540)
		game._campaign_room(spec[0],spec[1])
		var s=game._room
		if game.journal.page!="":game.journal.close()
		s.travel.disconnect(game._go)
		s.set_physics_process(false)
		s.time=36
		s.machine.set_physics_process(false)
		var act
		for e in get_nodes_in_group("enemy"):
			if e.get_parent()!=s:continue
			e.set_physics_process(false)
			if act==null:act=e
		var at: Vector2=s.anchor("roof") if spec[0]==0 else s.anchor("seam2") if spec[0]==2 else Vector2(s.blueprint.arena[0],s.blueprint.arena[1])
		s.player.position=at-Vector2(21,1)
		s.player._invuln=0
		if act:
			var ax: float=at.x+48
			act.position=Vector2(ax,s.ground(ax,at.y))
			if spec[1]==3:
				act._begin_chain()
				act.timer=act.wind*.48
				act.body.texture=act.poses[1]
				act.queue_redraw()
		s.eye.reset_smoothing()
		game.journal.hint_t=0
		game.journal.fade=0
		game.journal.msg_t=0
		for i in 60:await physics_frame
		await RenderingServer.frame_post_draw
		var im:=root.get_texture().get_image()
		if im.is_empty() or im.save_png(out.path_join(str(spec[2])+".png"))!=OK:
			quit(1);return
		print("LIGHT SAMPLE ",spec[2]," ",im.get_size()," draws=",Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME))
	game.audio.shutdown()
	game.queue_free()
	for i in 10:await process_frame
	quit()
