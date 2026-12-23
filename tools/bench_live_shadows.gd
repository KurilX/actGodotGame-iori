extends SceneTree
## Native benchmark: label | added foes | actors | route | samples | ms p50 | ms p95 | draws p50 | silhouettes p50 | 3D refresh | cumulative polygon rebuilds.
func _initialize()->void:run.call_deferred()

func run()->void:
	print("ADAPTER ",RenderingServer.get_video_adapter_name()," / ",RenderingServer.get_current_rendering_method())
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	Engine.max_fps=0
	root.size=Vector2i(960,540)
	var game=load("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game)
	game.preview=true
	for load_count in [0,24]:
		seed(834)
		game._campaign_room(2,0)
		var stage=game._room
		if game.journal.page!="":game.journal.close()
		stage.set_physics_process(false)
		stage.player.set_physics_process(false)
		stage.machine.set_physics_process(false)
		stage.eye.allow_shake=false
		for _i in load_count:stage._spawn(_i%3,1)
		var mobs:Array=[]
		for child in get_nodes_in_group("enemy"):
			if child.get_parent()!=stage:continue
			child.set_physics_process(false)
			mobs.append(child)
		var foot:Vector2=stage.anchor("west")
		foot.x+=124.
		foot.y=stage.ground(foot.x,foot.y)-1.
		var fixed=preload("res://src/campaign/eye.gd").new()
		fixed.allow_shake=false
		fixed.position=foot-Vector2(0,54)
		stage.add_child(fixed)
		fixed.set_physics_process(false)
		fixed.make_current()
		stage.eye=fixed
		for route in ["rest","fixed-path","scroll-path"]:
			var samples:Array[float]=[]
			var calls:Array[float]=[]
			var silhouettes:Array[float]=[]
			var cast_repaints:=0
			var paint:int=stage.stage_depth.render_count
			var last:=0
			for k in 238:
				var n:=k-58
				var spread:=float(n) if route!="rest" else 0.
				var px:=foot.x+72.*sin(spread*.027)
				var py:float=stage.ground(px,foot.y)-1.
				stage.player.global_position=Vector2(px,py)
				for i in mobs.size():
					var x:=foot.x+float(i%12-5)*24.+24.*sin(spread*.032+i*.36)
					var y:float=stage.ground(x,foot.y)-1.
					mobs[i].global_position=Vector2(x,y)
				fixed.position=foot-Vector2(0,54)+Vector2(60.*sin(spread*.019),0.) if route=="scroll-path" else foot-Vector2(0,54)
				fixed.force_update_scroll()
				await RenderingServer.frame_post_draw
				var now:=Time.get_ticks_usec()
				if n>=0:
					samples.append((now-last)/1000.)
					var count:=0
					var nodes:Array=mobs.duplicate()
					nodes.append(stage.player)
					for body in nodes:
						var receiver=body.get_node("ContactPrint")
						if receiver.silhouette.is_visible_in_tree():count+=1
					silhouettes.append(float(count))
					calls.append(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME))
				last=now
			var nodes:Array=mobs.duplicate()
			nodes.append(stage.player)
			for body in nodes:
				var sprite=body.get_node("ContactPrint").silhouette
				if "rebuild_count" in sprite:cast_repaints+=sprite.rebuild_count
			samples.sort();calls.sort();silhouettes.sort()
			print("BENCH|",load_count,"|",mobs.size()+1,"|",route,"|",samples.size(),"|","%.3f"%samples[90],"|","%.3f"%samples[170],"|",calls[90],"|",silhouettes[90],"|",stage.stage_depth.render_count-paint,"|",cast_repaints)
		fixed.queue_free()
	game.audio.shutdown()
	game.queue_free()
	for _i in 6:await process_frame
	quit()
