extends SceneTree
## Native physics fixtures, isolated saves. Door tests set up at a threshold, then use the
## real door state machine. Gallery tests stage at a real support, then only use player inputs.
var game
var checks := 0
var failures := 0
var failed_labels: Array[String] = []
func _initialize() -> void: run.call_deferred()
func test(ok: bool,label: String) -> void:
	checks+=1
	if not ok:
		failures+=1
		failed_labels.append(label)
		print("FAIL ",label)
func wait(n: int) -> void:
	for i in n: await physics_frame
func release() -> void:
	for k in ["jump","move_left","move_right","ui_down"]: Input.action_release(k)
func start(z: int,r: int):
	release()
	game._campaign_room(z,r)
	var s = game._room
	for e in get_nodes_in_group("enemy"): e.set_physics_process(false)
	s.player._invuln=900
	s.player.patterns=0
	return s
func fixture(p: CharacterBody2D,at: Vector2) -> void:
	release()
	p.position=at-Vector2(0,1)
	p.velocity=Vector2.ZERO
	await wait(6)
func drive_to(p: CharacterBody2D,pos: Vector2) -> bool:
	var ticks := 0
	# First settle at the launch point; incremental actions, no warps during the crossing.
	while ticks<235:
		var dx := pos.x-p.position.x
		if absf(dx)<13 and absf(pos.y-p.position.y)<4 and p.is_on_floor():
			release()
			return true
		if dx>6: Input.action_press("move_right")
		else: Input.action_release("move_right")
		if dx< -6: Input.action_press("move_left")
		else: Input.action_release("move_left")
		if p.is_on_floor() and absf(dx)<15 and p.position.y<pos.y-12:
			Input.action_press("ui_down")
			Input.action_press("jump")
		elif p.is_on_floor() and pos.y<=p.position.y+4 and absf(dx)<55:
			Input.action_release("ui_down")
			Input.action_press("jump")
		elif p.velocity.y>=0 or p.position.y<pos.y-4:
			Input.action_release("jump")
			Input.action_release("ui_down")
		ticks+=1
		await physics_frame
	release()
	return false
func galleries() -> void:
	for z in 12:
		for r in 4:
			var s = start(z,r)
			s.travel.disconnect(game._go)
			s.set_physics_process(false)
			s.machine.set_physics_process(false)
			for deck in s.machine.decks: deck.collision_layer=0
			var p: CharacterBody2D=s.player
			for lane in [1,2,3]:
				var rows: Array=s.blueprint.ledges.filter(func(v):return int(v[3])==lane)
				var first: Array=rows[0]
				var dest := Vector2(first[0]+float(first[2])/2,first[1])
				var base: float=s.ground(dest.x)
				for rr in s.blueprint.ledges:
					if rr[0]<=dest.x and dest.x<=rr[0]+rr[2] and rr[1]>dest.y+4: base=minf(base,rr[1])
				await fixture(p,Vector2(dest.x,base))
				var reached := await drive_to(p,dest)
				test(reached,"climb %d/%d lane %d y%.0f->%.0f got%s"%[z,r,lane,base,dest.y,p.position])
				if not reached: continue
				# Cover the entire static route, including dips, gaps and both rejoin ends.
				for i in range(1,rows.size()):
					var row: Array=rows[i]
					var next:=Vector2(row[0]+float(row[2])/2,row[1])
					var crossed:=await drive_to(p,next)
					test(crossed,"traverse %d/%d lane %d:%d %s->%s got%s"%[z,r,lane,i,dest,next,p.position])
					if not crossed: break
					dest=next
		print("atlas geometry ",z+1)
func mechanisms() -> void:
	for z in 12:
		var s=start(z,0)
		s.travel.disconnect(game._go)
		var m=s.machine
		var p: CharacterBody2D=s.player
		var d: Vector2
		await fixture(p,m.decks[0].position if m.kind in ["lift","tide","clock"] else m.a)
		match m.kind:
			"bell": test(m.active and m.decks[0].collision_layer==1,"bell bridge solid")
			"spore":
				await wait(15)
				test(p.position.y<m.a.y-38 and m.events>0,"spore impulse %s from %s (%d)"%[p.position,m.a,m.events])
			"lift":
				await wait(90)
				test(m.decks[0].position.y<m.a.y-40 and p.position.y<m.a.y-23,"lift carries player %s platform %s from %s"%[p.position,m.decks[0].position,m.a])
			"ice":
				await fixture(p,m.decks[0].position)
				await wait(110)
				test(m.ice_fall and m.decks[0].collision_layer==0,"ice breaks")
				await wait(270)
				test(not m.ice_fall and m.decks[0].collision_layer==1,"ice recovers")
			"tide":
				d=m.decks[0].position
				await wait(165)
				test(d.distance_to(m.decks[0].position)>28 and p.position.y<m.a.y-14,"tide carries player %s platform %s from %s"%[p.position,m.decks[0].position,m.a])
			"sand","mirror":
				await wait(15)
				d = m.b if m.kind=="sand" else m.mirror
				test(p.position.distance_to(d)<10 and m.events==1,m.kind+" arrival")
				await wait(160)
				test(p.position.distance_to(d)<10 and m.events==1,m.kind+" idle does not bounce")
			"vine":
				await wait(75)
				test(m.active and m.decks[2].collision_layer==1,"vine grew")
				await wait(680)
				test(m.decks[0].collision_layer==0,"vine retracts")
			"wind":
				Input.action_press("jump")
				await wait(67)
				Input.action_release("jump")
				test(p.position.y<m.a.y-76 and m.events>0,"wind exceeds single jump")
			"fold": test(m.mode==1 and m.decks[2].position.x<m.a.x,"page rotates")
			"clock":
				d=m.decks[0].position
				await wait(80)
				test(m.hold>0 and m.decks[0].position.distance_to(d)<1,"time stop")
				await wait(350)
				test(m.decks[0].position.distance_to(d)>9,"time restarts")
			"loom":
				test(m.charge==1 and not m.active,"first thread not enough")
				await fixture(p,m.b)
				test(m.charge==3 and m.active and m.decks[2].collision_layer==1,"two threads form bridge")
		print("atlas mechanic ",m.kind)
func doors() -> void:
	game.wins=4095
	game.trials=4095
	game.knot_paths=4095
	game.gold_paths=4095
	for id in 48:
		var list: Array=preload("res://src/campaign/book.gd").field(id/4,id%4).doors
		for k in list.size():
			var row: Dictionary=list[k]
			if int(row.to)==48: continue
			var s=start(id/4,id%4)
			var d: Dictionary=s.exits[k]
			await fixture(s.player,d.at)
			s.time=1
			if d.slot=="west": Input.action_press("move_left")
			elif d.slot=="east": Input.action_press("move_right")
			var n:=0
			while game._room==s and n<130:
				await physics_frame
				n+=1
			release()
			var t=game._room
			var ok: bool=t!=s and t.zone*4+t.room==int(row.to) and t.entry==int(row.entry)
			test(ok,"door %d:%s -> %s"%[id,d.slot,row.to])
			if ok:
				var back: Dictionary=t.exits[int(row.entry)-10]
				test(t.player.position.distance_to(back.at)<37,"arrival %d:%s"%[id,d.slot])
				await wait(92)
				test(game._room==t,"no idle bounce %d:%s"%[id,d.slot])
		if id%4==3: print("atlas doors chapter ",(id+1)/4)
func run() -> void:
	game=preload("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game)
	game.preview=true
	var args:=OS.get_cmdline_user_args()
	if not "--doors-only" in args and not "--geometry-only" in args: await mechanisms()
	if not "--doors-only" in args and not "--mechanisms-only" in args: await galleries()
	if not "--geometry-only" in args and not "--mechanisms-only" in args: await doors()
	release()
	game.audio.shutdown()
	game.queue_free()
	for i in 10:
		OS.delay_msec(12)
		await process_frame
	print("PASS" if failures==0 else "FAIL"," atlas native: ",checks," checks, ",failures," failures")
	quit(1 if failures else 0)
