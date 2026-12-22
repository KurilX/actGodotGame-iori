extends SceneTree
## Traverse all physical surfaces with action inputs. Combat checks use live hitboxes.
var game
var checks := 0
var failures := 0
var performed := []
func _initialize() -> void:
	run.call_deferred()

func ticks(n: int) -> void:
	for i in n: await physics_frame

func check(ok: bool,s: String) -> void:
	checks += 1
	if not ok:
		failures += 1
		print("FAIL ",s)

func press(key: String,n:=2) -> void:
	Input.action_press(key)
	await ticks(n)
	Input.action_release(key)

func run() -> void:
	game = preload("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game)
	game.preview = true
	game.wins = 0
	game.skill_tree.from_save_array(["seam","pierce_weave","mend_veil"])
	for z in 12:
		for m in 4:
			game._campaign_room(z,m)
			var stage = game._room
			var p = stage.player
			# No warping, no speed changes. Isolate terrain by freezing enemy AI.
			for foe in get_nodes_in_group("enemy"):
				foe.set_physics_process(false)
			p._invuln = 60
			stage.travel.disconnect(game._go)
			await ticks(10)
			Input.action_press("move_right")
			var reached := false
			for i in 2100:
				await physics_frame
				if paused: break
				if p.is_on_wall() and p.is_on_floor():
					Input.action_press("jump")
				elif p.velocity.y>=0:
					Input.action_release("jump")
				if p.position.x>stage.width-68:
					reached = true
					break
			Input.action_release("move_right")
			Input.action_release("jump")
			check(reached,"walk %d-%d x %.0f"%[z,m,p.position.x])
			if m==0:
				check(stage.seals==2,"pickup path %d collected %d"%[z,stage.seals])
			if paused: game.journal.close()
			await ticks(2)
		print("walk ",z)
	for pair in [["JJL","挑月"],["JL","飞梭"],["LJ","引线"],["LJL","补幕"],["KJ","穿梭"],["SJ","浮绣"],["SL","落针"],["JJJL","贯穿织"]]:
		game._campaign_room(0,0)
		var p = game._player
		performed.clear()
		p.technique.connect(func(label): performed.append(label))
		await ticks(15)
		for key in pair[0]:
			await press({"J":"attack","L":"heavy","S":"jump","K":"dash"}[key],7)
			for i in 98:
				await physics_frame
				if game._pierce_fx.is_active() and not performed.has("贯穿织"): performed.append("贯穿织")
				if key=="S" or key=="K": break
				if p.state!=p.State.ATTACK or p._get_attack_timer()>float(p._current_seg().dur)*0.47: break
		for i in 108:
			await physics_frame
			if game._pierce_fx.is_active() and not performed.has("贯穿织"): performed.append("贯穿织")
		check(performed.has(pair[1]),str(pair)+" got "+str(performed))
	game._campaign_room(0,0)
	await ticks(12)
	var dummy
	for child in game._room.get_children():
		if child.get_script()==preload("res://src/world/training_dummy.gd"): dummy=child
	var p = game._player
	p.position.x = dummy.position.x-25
	var hp: int = dummy.get_hp()
	await press("heavy")
	await ticks(15)
	check(dummy.get_hp()==hp,"no damage during windup")
	await ticks(21)
	check(dummy.get_hp()==hp-5,"heavy connects once")
	await ticks(65)
	check(dummy.get_hp()==hp-5,"no double damage")
	await press("dash")
	p.try_perfect_dodge()
	await press("attack")
	await ticks(95)
	check(p.move_name=="返照","dodge counter")
	game.audio.shutdown()
	game.queue_free()
	# Fixed-fps tests may outrun the audio mixing thread.
	for end_frame in 10:
		OS.delay_msec(12)
		await process_frame
	await ticks(3)
	print("PASS" if failures==0 else "FAIL"," thread input: ",checks," checks, ",failures," failures")
	quit(1 if failures else 0)
