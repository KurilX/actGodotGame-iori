extends SceneTree
## Tests authored front plane registration, actual perspective, and tier cleanup.
## Requires --rendering-method gl_compatibility with a display for pixel tests.
var count:=0
var failures:=0

func check(ok: bool,name: String) -> void:
	count+=1
	if not ok:
		failures+=1
		printerr("FAIL STAGE ",name)

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var real:=DisplayServer.get_name()!="headless"
	var native:=not "--no-stage-shell" in OS.get_cmdline_user_args()
	var game=preload("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game)
	game.preview=true
	for z in 12:
		check(load("res://art/hd2d/stage/zone_%02d.glb"%(z+1)) is PackedScene,"included shell %d"%(z+1))
		for room in 4:
			game._campaign_room(z,room)
			var stage=game._room
			if game.journal.page!="":game.journal.close()
			stage.set_physics_process(false)
			stage.player.set_physics_process(false)
			stage.eye.allow_shake=false
			var s=stage.stage_depth
			var location: Vector2=stage.player.global_position
			var doors: int=stage.exits.size()
			check(s.enabled==real,"graphics renderer selects stage")
			if real:
				check(s.studio.size==Vector2i(480,270) and s.studio.transparent_bg,"one bounded transparent render target")
				check(s.max_triangles>256 and s.max_triangles<=18000,"rooms generate structural mesh")
				check(not native or s.module_count>0,"attached modular Blender walls")
				check(stage.lighting.spatial_stage and not stage.diorama.visible,"no prop-display fallback in full tier")
				check(s.find_children("*","CollisionObject3D",true,false).is_empty(),"no 3D physics")
				check(s.find_children("*","CollisionObject2D",true,false).is_empty(),"no new 2D collisions")
				s._position_camera(true)
				check(s.cue_alignment_error(location)<.04 and s.cue_alignment_error(location+Vector2(158,-78))<.04,"registered playable plane")
				var front: Vector2=s.eye.unproject_position(Vector3(location.x+108,-location.y,0))
				var back: Vector2=s.eye.unproject_position(Vector3(location.x+108,-location.y,-195))
				check(front.distance_to(back)>9.0,"back wall has optical parallax")
				check(s.materials[0].get_shader_parameter("room_key_xy")==stage.lighting.actor.get_shader_parameter("room_key_xy"),"light source shared")
				check(s.materials[0].get_shader_parameter("room_shutters")==stage.lighting.actor.get_shader_parameter("room_shutters"),"opaque mask shared")
				var n: int=s.render_count
				s._position_camera(false)
				check(s.render_count==n,"still view does not redraw")
			stage.lighting.set_grade(1)
			check(not s.enabled and s.studio==null and stage.diorama.visible,"soft uses baked art")
			stage.lighting.set_grade(0)
			check(not stage.diorama.visible and not stage.lighting.spatial_stage and s.studio==null,"off original room")
			check(stage.player.global_position==location and stage.exits.size()==doors,"quality leaves actor+doors unchanged")
			await process_frame
	game.audio.shutdown()
	game.queue_free()
	for i in 12:await process_frame
	print("STAGE DEPTH: ",count," checks, ",failures," failures (real renderer=",real,")")
	quit(1 if failures else 0)
