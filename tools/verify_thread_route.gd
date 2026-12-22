extends SceneTree
## Walk the real menu and portal state machine using a memory-only save.
class MemorySave extends "res://src/systems/save_system.gd":
	var value := ""
	func _storage_get() -> String: return value
	func _storage_set(text: String) -> void: value = text
	func _storage_remove() -> void: value = ""

var game
var errors := 0
var checks := 0
func _initialize() -> void:
	run.call_deferred()

func frames(n: int) -> void:
	for i in n: await physics_frame

func test(ok: bool,msg: String) -> void:
	checks += 1
	if not ok:
		errors += 1
		print("FAIL ",msg)

func button(key: Key) -> void:
	var e := InputEventKey.new()
	e.keycode = key
	e.pressed = true
	Input.parse_input_event(e)
	await frames(3)
	e = e.duplicate()
	e.pressed = false
	Input.parse_input_event(e)
	await frames(4)

func joy_button(which: JoyButton) -> void:
	var e := InputEventJoypadButton.new()
	e.button_index = which
	e.pressed = true
	Input.parse_input_event(e)
	await frames(3)
	e.pressed = false
	Input.parse_input_event(e)
	await frames(4)

func tap(local: Vector2) -> void:
	var e := InputEventScreenTouch.new()
	e.position = game.journal.get_global_transform_with_canvas() * local
	e.index = 0
	e.pressed = true
	root.push_input(e,true)
	await frames(2)
	e.pressed = false
	root.push_input(e,true)
	await frames(4)

func leave_right() -> void:
	var room = game._room
	var p = game._player
	room.time = maxf(room.time,1)
	p.position = room.anchor("east")
	Input.action_press("move_right")
	await frames(6)
	Input.action_release("move_right")
	await frames(4)

func run() -> void:
	game = preload("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game)
	var save := MemorySave.new()
	game.add_child(save)
	game.save = save
	game._menu.bind_save(save)
	await frames(3)
	test(game._menu.visible,"menu")
	await button(KEY_ENTER)
	test(paused and game.journal.page=="story","first story")
	if not game.campaign:
		quit(1)
		return
	await frames(24)
	test(game.audio._bgm_player.can_process() and not game._room.can_process(),"music plays while enemies are paused")
	var still: float = game._room.time
	await button(KEY_ENTER)
	test(paused and game.journal.reel.index==1 and game._room.time==still,"next shot; game stays paused")
	await frames(24)
	await button(KEY_ESCAPE)
	test(not paused and save.has_save(),"skip from story")
	await button(KEY_M)
	test(paused and game.journal.page=="route","map")
	await frames(24)
	await button(KEY_ESCAPE)
	test(not paused,"map close")
	await button(KEY_TAB)
	test(game.journal.page=="manual","manual")
	game.journal.close()
	# Take the optional platform in chapter one and collect a timed fragment.
	game._player.position = game._room.branch-Vector2(0,1)
	await frames(130)
	test(game._room.room==2,"trial entered")
	await leave_right()
	test(game._room.room==2 and paused and game.journal.page=="memory","fragment interrupts the exit before travel")
	test(save.get_data().thread.trials==1 and game.journal.reel.caption()==game._room.region.memory,"fragment saved before playback")
	await frames(24)
	await tap(game.journal.SKIP.get_center())
	test(not paused,"touch skips fragment")
	game._player.position = game._room.anchor("west")
	Input.action_press("move_left")
	await frames(8)
	Input.action_release("move_left")
	await frames(5)
	test(game._room.room==0 and game.journal.page=="","return from trial without repeating chapter intro")
	for z in 12:
		if paused:
			test(game.journal.page=="story" and game.journal.reel.caption()==game._room.region.intro,"authored intro %d"%z)
			await frames(24)
			await button(KEY_ESCAPE)
		var room = game._room
		test(room.zone==z and room.room==0,"chapter %d entrance"%z)
		await leave_right()
		test(game._room==room,"locked gate")
		for knot in room.knots.duplicate():
			game._player.position = knot+Vector2(0,26)
			await frames(3)
		await leave_right()
		room = game._room
		test(room.room==1,"chapter %d guardians"%z)
		for foe in get_nodes_in_group("enemy"):
			if foe.marked: foe.take_hit(1000,0)
		await frames(4)
		await leave_right()
		room = game._room
		test(room.room==3,"chapter %d boss"%z)
		test(paused and game.journal.page=="duel_intro","first boss entrance %d"%z)
		await frames(25)
		await joy_button(JOY_BUTTON_B)
		test(not paused and game.journal.page=="" and not game._player.is_dashing(),"controller skips without dashing")
		if room.boss==null:
			quit(1)
			return
		room.boss.take_hit(2000,0)
		await frames(138)
		test(game.journal.page=="victory","chapter %d reward"%z)
		test(paused and game.journal.reel.caption()==room.region.outro,"authored boss line")
		if z==0:
			var stop: float = room.time
			await frames(560)
			test(room.time==stop and game.journal.reel.index==1,"automatic cut keeps room paused")
			await frames(540)
			test(not paused and game.journal.page=="","automatic victory hands back control")
		else: game.journal.close()
		await frames(75)
		test(bool(save.get_data().thread.wins&(1<<z)),"persist win")
		if z==2:
			game.shortcuts |= 1<<47
			game._write_save()
			var code := save.export_payload()
			game._return_to_menu()
			await frames(3)
			save.clear()
			test(save.import_payload(code),"save code round trip")
			game._on_continue()
			await frames(5)
			test(bool(game.shortcuts & (1<<47)),"48th latch survives portable save")
			test(not paused and game._room.boss_won and game._room.zone==2 and game._player.mend_enabled,"continue without duplicate cutscene")
			Input.action_press("jump")
			await frames(15)
			Input.action_release("jump")
			await frames(12)
			Input.action_press("jump")
			await frames(4)
			Input.action_release("jump")
			var silk := 0
			for child in game._room.get_children():
				if child.get_script()==preload("res://src/campaign/bridge.gd"): silk+=1
			test(silk==1,"woven bridge")
			await frames(100)
			test(game._player.is_on_floor() and game._player.position.y<280,"bridge supports player")
			await frames(132)
			test(game._player.is_on_floor(),"bridge recovery")
		await leave_right()
	test(game.journal.page=="ending" and game.journal.reel.shots[-1][1]=="晨光入城","normal ending")
	await frames(24)
	await button(KEY_ESCAPE)
	test(paused and not game.journal.playing and game.journal.page=="ending","skip ending to choice, not gameplay")
	game.journal.close()
	await frames(4)
	game.trials = 4095
	await leave_right()
	test(game.journal.page=="ending" and game.wins==4095 and game.journal.reel.shots[-1][1]=="双针同归","complete ending")
	await frames(1200)
	test(paused and game.journal.page=="ending" and not game.journal.playing,"full ending waits for choice")
	game.journal._select("menu")
	await frames(6)
	test(game._menu.visible and not paused,"return to title")
	game._menu._activate(0)
	test(game._menu.visible and save.has_save() and game._menu._cancel_focused,"protect existing save")
	await button(KEY_RIGHT)
	await button(KEY_ENTER)
	await frames(3)
	test(game.wins==0 and game.trials==0 and not game._player.mend_enabled,"new save reset")
	game._return_to_menu()
	save.write_snapshot({"hearts":3,"max_hearts":5,"skills":["seam","pierce_weave"],"boss_defeated":true})
	await frames(3)
	game._on_continue()
	await frames(5)
	test(game.wins==1 and game._room.zone==1,"legacy save migration")
	game._enter_menu()
	game.audio.shutdown()
	game.queue_free()
	# Fixed-fps tests may outrun the audio mixing thread.
	for end_frame in 10:
		OS.delay_msec(12)
		await process_frame
	await frames(8)
	print("PASS" if errors==0 else "FAIL"," thread route: ",checks," checks, ",errors," failures")
	quit(1 if errors else 0)
