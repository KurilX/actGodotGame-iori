extends SceneTree
## Closing a passage must block the player; merely drawing bars is not sufficient.
## Likewise the remote lever has to persist when the owner returns from a real room load.
var game
var checks:=0
var bad:=0
func _initialize()->void: run.call_deferred()
func check(ok: bool,s: String)->void:
	checks+=1
	if not ok:
		bad+=1
		print("FAIL HOLLOW ",s)
func wait(n: int)->void:
	for i in n: await physics_frame
func fixture(s,p: Vector2)->void:
	s.player.position=p-Vector2(0,1)
	s.player.velocity=Vector2.ZERO
	await wait(8)
func run()->void:
	game=preload("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game);game.preview=true
	var total:=0
	for id in 48:
		game._campaign_room(id/4,id%4)
		var s=game._room
		s.time=-500
		s.player._invuln=999
		s.machine.set_physics_process(false)
		for deck in s.machine.decks: deck.collision_layer=0
		for f in get_nodes_in_group("enemy"):f.set_physics_process(false)
		if id%4==0:
			game.journal.open("route");game.journal._select("field")
			check(game.journal.page=="field" and paused,"live field sheet")
			game.journal.close()
		if s.machine.kind in ["bell","vine","fold","loom","ice"]:
			for p in s.machine.forward_arch:
				var body:=Rect2(p.x-12,p.y-39,24,40)
				check(not s.geometry.solids.any(func(e):return body.intersects(Rect2(e[0],e[1],e[2],e[3]))),"deck inside rock %d %s"%[id,p])
		var g: Dictionary=s.geometry.shortcut
		if g.is_empty():continue
		total+=1
		var lever:=Vector2(g.lever[0],g.lever[1])
		var centre: float=g.wall[0]+g.wall[2]*.5
		var side: float=signf(lever.x-centre)
		var x:=centre-side*39
		var before:=Vector2(x,s.ground(x,lever.y))
		await fixture(s,before)
		var key: String="move_right" if side>0 else "move_left"
		Input.action_press(key)
		await wait(62)
		Input.action_release(key)
		check(is_instance_valid(s.return_gate) and (s.player.position.x-centre)*side<0,"gate blocks near-side: %d"%id)
		await fixture(s,lever)
		await wait(3)
		check(not is_instance_valid(s.return_gate) and bool(game.shortcuts & (1<<id)),"lever opens gate: %d"%id)
		game._campaign_room(id/4,id%4)
		s=game._room
		check(not is_instance_valid(s.return_gate),"return remembers opening: %d"%id)
	check(total>=36,"passages represented")
	game.audio.shutdown();game.queue_free()
	for i in 10:
		OS.delay_msec(10)
		await process_frame
	print("PASS" if bad==0 else "FAIL"," hollow integration: ",checks," checks, ",bad," failures, ",total," return gates")
	quit(0 if bad==0 else 1)
