extends SceneTree
## Uses preview mode throughout. No access to the player's save slot for writes.
const Book := preload("res://src/campaign/book.gd")
var game
var checks := 0
var errors := 0

func _initialize() -> void:
	run.call_deferred()

func check(ok: bool, label: String) -> void:
	checks += 1
	if not ok:
		errors += 1
		print("FAIL ",label)

func ticks(n: int) -> void:
	for i in n: await physics_frame

func run() -> void:
	game = preload("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game)
	game.preview = true
	var names := {}
	var total := 0
	for z in 12:
		var data := Book.zone(z)
		check(data.rooms.size()==4 and data.chains.size()==3, data.name)
		for name in data.mobs+[data.boss]:
			names[name]=true
		for m in 4:
			game._campaign_room(z,m)
			var stage = game._room
			var p = stage.player
			total += stage.width
			var id := "%02d/%s"%[z,data.rooms[m]]
			await ticks(10)
			check(p.is_on_floor(),id+" grounded")
			check(stage.exits.size()>=2,id+" doors")
			check(stage.eye.is_current(),id+" camera")
			check(game.audio._current_zone==("duel" if m==3 else "land")+str(z),id+" music")
			var layout: String = stage.pattern
			for i in range(1,layout.length()):
				check(absi(int(layout[i])-int(layout[i-1]))<=1,id+" step "+str(i))
			for e in get_nodes_in_group("enemy"):
				check(e.body.texture!=null,id+" enemy texture")
			if m==0:
				check(stage.knots.size()==2 and stage.exits.any(func(e): return e.slot=="fork" and e.branch and e.room==2),id+" fork")
				for knot in stage.knots.duplicate():
					p.position = knot+Vector2(0,25)
					await ticks(2)
				check(stage.seals==2,id+" knots")
			if m==1:
				check(stage.lanterns.size()==2,id+" sky path")
				for lamp in stage.lanterns.duplicate():
					p.position=lamp+Vector2(0,21)
					await ticks(2)
				check(stage.lifted and stage.seals==1,id+" alternate seal")
				for foe in get_nodes_in_group("enemy"):
					if foe.marked: foe.take_hit(999,0)
				await ticks(2)
				check(stage.seals==2,id+" guards")
			if m==2:
				p.position.x = 121
				await ticks(2)
				check(stage.running,id+" trial")
				match data.trial:
					"疾行":
						p.position = stage.point(stage.pattern.length()-1)
						stage.time = 1
						Input.action_press("move_right")
						stage._check_portals(0.01)
						Input.action_release("move_right")
					"连击":
						for i in 6: stage._impact(null,1)
					"守望":
						stage.elapsed = stage.trial_limit
						await ticks(2)
					_:
						for foe in get_nodes_in_group("enemy"): foe.take_hit(999,0)
				check(bool(game.trials & (1<<z)),id+" reward")
				await ticks(4)
			if m==3:
				var boss = stage.boss
				check(boss!=null,id+" boss")
				var calls := []
				boss.skill_started.connect(func(key): calls.append(key))
				for phase in 3:
					boss.hp = [boss.max_hp,int(boss.max_hp*0.55),int(boss.max_hp*0.25)][phase]
					p.position.x = boss.position.x-82
					p._invuln = 100
					boss._begin_chain()
					var count := 0
					while boss.beat!=boss.Beat.REST and count<900:
						await physics_frame
						count += 1
					check(boss.phase==phase+1 and count<900,id+" phase "+str(phase))
				check(calls.size()>=8,id+" actions "+str(calls))
				boss.take_hit(999,0)
				await ticks(5)
				check(stage.boss_won and bool(game.wins&(1<<z)),id+" victory")
		print("zone ",z+1," errors ",errors)
	check(names.size()==48,"distinct enemy names")
	check(game.trials==4095 and game.wins==4095,"all regions")
	check(game.skill_tree.is_unlocked("mend_veil"),"skill rewards")
	check(total>=24000,"length")
	game._campaign_room(0,0)
	await ticks(5)
	var st = game._room
	st.player.position=st.branch-Vector2(0,1)
	await ticks(130)
	check(game._room.room==2,"fork to trial")
	game._player.take_damage(100,0)
	await ticks(4)
	check(game.journal.page=="failed","death")
	game.journal._select("again")
	await ticks(5)
	check(game._player.get_hearts()==8 and not paused,"retry")
	game._campaign_room(11,3)
	await ticks(3)
	check(game._room.boss_won and not game._room.boss,"do not respawn slain boss")
	game._go(12,0)
	check(game.journal.page=="ending","ending")
	game.journal.close()
	game._campaign_room(2,3,0,true)
	await ticks(3)
	check(game._room.boss!=null,"rematch")
	game._enter_menu()
	game.audio.shutdown()
	game.queue_free()
	# Fixed-fps tests may outrun the audio mixing thread.
	for end_frame in 10:
		OS.delay_msec(12)
		await process_frame
	await ticks(6)
	print("PASS" if errors==0 else "FAIL"," thread: ",checks," checks, ",errors," failures, ",total,"px")
	quit(1 if errors else 0)
