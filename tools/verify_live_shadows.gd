extends SceneTree
## A native Compatibility renderer exercises projection, clipping and live world
## integration. Headless still covers the deterministic emitter and blend math.
const Field:=preload("res://src/campaign/shadow_field.gd")
var count:=0
var failures:=0

func check(ok:bool,label:String)->void:
	count+=1
	if not ok:failures+=1;printerr("FAIL SHADOW: ",label)

func _initialize()->void:run.call_deferred()

func math_checks()->void:
	var field:=Field.new()
	var a:=field.add(Vector2(-72,-61),159,1.)
	var b:=field.add(Vector2(72,-61),159,1.)
	var l:=field.sample(Vector2(-20,0),0.)
	var m:=field.sample(Vector2.ZERO,0.)
	var r:=field.sample(Vector2(20,0),0.)
	check(l.x>.09 and absf(m.x)<.001 and r.x<-.09,"independent opposite casts around symmetric sources")
	check(m.z<l.z and m.z<r.z,"two opposed lamps softly fill each other's shadow")
	for x in range(-31,31):
		var p:=field.sample(Vector2(x,0),0.)
		var q:=field.sample(Vector2(x+1,0),0.)
		check(absf(p.x-q.x)<.04 and absf(p.z-q.z)<.04,"blend has no nearest-switch snap at "+str(x))
	field.change(a,Vector2(-72,-61),46,1.)
	check(field.sample(Vector2.ZERO,0.).x<-.30,"radius limits the contributing fixture")
	field.change(b,Vector2(72,-61),159,.33)
	check(field.sample(Vector2.ZERO,0.).z<m.z,"lower energy lightens shadow")
	field.change(b,Vector2(-68,-35),159,1.)
	var shallow:=field.sample(Vector2.ZERO,0.)
	field.change(b,Vector2(-68,-108),220,1.)
	var steep:=field.sample(Vector2.ZERO,0.)
	check(shallow.x>steep.x and steep.x>0.,"lower light angle lengthens the projection")
	field.change(b,Vector2(-68,-108),220,1.,false)
	check(field.sample(Vector2.ZERO,0.)==Vector3.ZERO,"disabled or out-of-range emitters cast nothing")
	field.clear()
	field.add(Vector2(-133,-61),170,.93)
	var cross_a:=field.sample(Vector2(-128.01,0),0.)
	var cross_b:=field.sample(Vector2(-127.99,0),0.)
	check(cross_a.distance_to(cross_b)<.001,"lamp influence maintains continuity across spatial bin borders")
	field.clear()
	var c:=field.add(Vector2(-60,-55),180,1.,true)
	var before:=field.sample(Vector2.ZERO,0.)
	field.change(c,Vector2(60,-55),180,1.)
	var after:=field.sample(Vector2.ZERO,0.)
	check(before.x>.30 and after.x<-.30 and not field.dirty,"moving lamp updates both bearing and power without spatial index rebuild")

func deck(host:Node,foot:Vector2)->AnimatableBody2D:
	var node:=AnimatableBody2D.new()
	node.sync_to_physics=false
	node.collision_layer=1;node.collision_mask=0
	node.position=foot
	var shape:=CollisionShape2D.new()
	var rect:=RectangleShape2D.new()
	rect.size=Vector2(74,5)
	shape.shape=rect
	shape.position.y=2.5
	shape.one_way_collision=true
	node.add_child(shape);host.add_child(node)
	return node

func tick()->void:
	for i in 5:await physics_frame

func run()->void:
	math_checks()
	var native:=DisplayServer.get_name()!="headless"
	if native:
		var game=load("res://scenes/bootstrap.tscn").instantiate()
		root.add_child(game);game.preview=true
		for z in 12:
			for room in 4:
				game._campaign_room(z,room)
				var st=game._room
				if game.journal.page!="":game.journal.close()
				var built:RefCounted=st.lighting.shadow_field
				built.sample(st.player.global_position,st.player.global_position.y)
				check(built.emitters.size()>0 and built.peak_bucket<=built.MAX_PER_CELL,"real registered lights and bounded bins for room %d/%d (fixtures %d, peak bucket %d)"%[z,room,built.emitters.size(),built.peak_bucket])
				await process_frame
		game._campaign_room(2,0)
		var s=game._room
		if game.journal.page!="":game.journal.close()
		s.set_physics_process(false)
		s.machine.set_physics_process(false)
		s.eye.allow_shake=false
		var hero:CharacterBody2D=s.player
		hero.set_physics_process(false)
		var mob:CharacterBody2D=null
		for unit in get_nodes_in_group("enemy"):
			if unit.get_parent()!=s:continue
			unit.set_physics_process(false)
			if not mob:mob=unit
		var ground:Vector2=s.anchor("west")+Vector2(43,-33)
		var plane:=deck(s,ground)
		hero.global_position=ground+Vector2(-21,-1)
		mob.global_position=ground+Vector2(22,-1)
		hero.get_node("Visual/AnimatedSprite2D").pause()
		var fixed=preload("res://src/campaign/eye.gd").new()
		fixed.position=ground-Vector2(0,28);fixed.allow_shake=false
		s.add_child(fixed);fixed.set_physics_process(false);fixed.make_current();fixed.force_update_scroll()
		s.eye=fixed
		var field:RefCounted=s.lighting.shadow_field
		field.clear()
		var a:int=field.add(ground+Vector2(-72,-61),157.,1.)
		var b:int=field.add(ground+Vector2(72,-61),157.,1.)
		await tick()
		var hc=hero.get_node("ContactPrint")
		var mc=mob.get_node("ContactPrint")
		var pose:Node=hc.silhouette
		check(pose.is_visible_in_tree() and mc.silhouette.is_visible_in_tree(),"two actors share a real moving deck")
		check(hc.lamp_vector.x>.075 and mc.lamp_vector.x<-.075,"two actors in the same frame get their own caster")
		check(pose.material==mc.silhouette.material,"one shared 2D shadow material")
		var first:Vector3=hc.lamp_vector
		var paints:int=s.stage_depth.render_count
		var repaints:int=pose.rebuild_count
		await tick()
		check(pose.rebuild_count==repaints,"same pose, support, light and camera do not rebuild")
		field.change(a,ground+Vector2(-72,-61),18.,1.)
		await tick()
		check(hc.lamp_vector.x<-.25 and hc.lamp_vector.x<first.x,"live radius changes the dominant lamp without moving the camera")
		field.change(b,ground+Vector2(-68,-56),159.,1.)
		await tick()
		check(hc.lamp_vector.x>.25 and s.stage_depth.render_count==paints,"moving emitter changes shadow without 3D redraw")
		var old_strength:float=pose.self_modulate.a
		field.change(b,ground+Vector2(-68,-56),159.,.50)
		await tick()
		check(pose.self_modulate.a<old_strength and s.stage_depth.render_count==paints,"changed light energy lightens just the shadow")
		hero.position.x=ground.x+34.
		await tick()
		var clipped_ok:bool=pose.clipped.size()>=3 and pose.clipped.size()<=6
		for p:Vector2 in pose.clipped:
			clipped_ok=clipped_ok and p.x>=hc.bounds.x-.001 and p.x<=hc.bounds.y+.001
		check(clipped_ok and hc.bounds.y<5.,"cast geometry clipped to one solid ledge, does not cross shaft")
		hero.global_position=ground+Vector2(-21,-38)
		await tick()
		check(hc.global_position.y==ground.y and hc.strength<.60,"airborne pose contact stays on actual ground")
		plane.position.y-=12.
		await tick()
		check(hc.global_position.y==ground.y-12.,"moving receiver carries the shadow at real surface height")
		hero.global_position.x+=80000.
		await tick()
		check(not hc.is_visible_in_tree(),"remote actor culled before receiver and light queries")
		hero.global_position=ground+Vector2(-21,-38)
		field.change(b,ground+Vector2(-68,-56),159.,0.,false)
		await tick()
		check(hc.visible and not pose.visible,"unlit player keeps ambient contact, no directional silhouette")
		var before:Vector2=hero.global_position
		var doors:int=s.exits.size()
		s.lighting.set_grade(1)
		check(not pose.visible and field.emitters.is_empty(),"Soft drops full-stage cast")
		s.lighting.set_grade(0)
		check(not s.stage_depth.enabled and not hc.cast_light and hero.global_position==before and s.exits.size()==doors,"Off leaves original terrain and simulation intact")
		game.audio.shutdown();game.queue_free()
		for i in 6:await process_frame
	print("LIVE SHADOW ",count," checks, ",failures," failures; actual renderer=",native)
	quit(1 if failures else 0)
