extends SceneTree
## Real menu, pause controller, village road and authored NPCs. Never opens a personal save.
const Village := preload("res://src/campaign/village.gd")
class MemorySave extends "res://src/systems/save_system.gd":
	var value := ""
	func _storage_get() -> String: return value
	func _storage_set(s: String) -> void: value = s
	func _storage_remove() -> void: value = ""

var game
var v
var checks := 0
var failures := 0
func _initialize() -> void:
	run.call_deferred()

func wait(n: int) -> void:
	for i in n: await physics_frame

func check(ok: bool,note: String) -> void:
	checks += 1
	if not ok:
		failures += 1
		print("FAIL village: ",note)

func key(k: Key) -> void:
	var e := InputEventKey.new()
	e.keycode = k
	e.pressed = true
	root.push_input(e,true)
	await wait(2)
	e = e.duplicate()
	e.pressed = false
	root.push_input(e,true)
	await wait(23)

func pad(b: JoyButton) -> void:
	var e := InputEventJoypadButton.new()
	e.button_index = b
	e.pressed = true
	root.push_input(e,true)
	await wait(2)
	e = e.duplicate()
	e.pressed = false
	root.push_input(e,true)
	await wait(23)

func touch(point: Vector2,pressed: bool,index := 0) -> void:
	var e := InputEventScreenTouch.new()
	e.position = game.journal.get_global_transform_with_canvas()*point
	e.pressed = pressed
	e.index = index
	root.push_input(e,true)
	await wait(2)

func tap(point: Vector2) -> void:
	await touch(point,true)
	await touch(point,false)
	await wait(22)

func walk(to: float) -> void:
	var right: bool = v.wx<to
	var action := "move_right" if right else "move_left"
	Input.action_press(action)
	for i in 740:
		await physics_frame
		if (right and v.wx>=to) or (not right and v.wx<=to): break
	Input.action_release(action)
	await wait(2)
	check(absf(v.wx-to)<3,"walk to actual world coordinate %s (at %s)"%[to,v.wx])

func listen(i: int,delivered := false) -> void:
	await walk(v.data.npcs[i].x)
	await key(KEY_E)
	check(v.mode=="talk" and v.speaker==i,"talk to distinct person")
	if delivered: check("瓷扣" in v.lines[0],"cross-village alternate dialogue")
	await key(KEY_ENTER)
	await key(KEY_ENTER)
	check(bool(v.notes & (1<<(i+3*v.area))),"completed encounter recorded")

func run() -> void:
	game = preload("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game)
	var save := MemorySave.new()
	game.add_child(save)
	game.save=save
	game._menu.bind_save(save)
	await wait(3)
	await key(KEY_ENTER)
	check(game.journal.page=="story","campaign starts through main menu")
	await key(KEY_ESCAPE)
	v=game.journal.village
	check(not Village.available(1,game.wins),"forest stays chapter-gated")
	# Walk naturally from the campaign spawn to its trail sign.
	Input.action_press("move_right")
	for i in 120:
		await physics_frame
		if game._player.position.x>=125: break
	Input.action_release("move_right")
	await wait(8)
	check(Village.at_sign(game._room),"real sign reachable on foot")
	var room=game._room
	var hp:int=game._player.get_hearts()
	await key(KEY_E)
	check(paused and game.journal.page=="village" and v.area==0,"use physical sign")
	if not paused or game.journal.page!="village":
		quit(1)
		return
	var frozen:Vector2=game._player.position
	var clock:float=room.time
	check(v.wx==48 and v.ground_y(48)==178,"correct porcelain landing")
	await touch(Village.RIGHT.get_center(),true,1)
	await wait(32)
	await touch(Village.RIGHT.get_center(),false,1)
	var rest:float=v.wx
	await wait(15)
	check(rest>60 and v.wx==rest,"touch walking and release")
	await listen(0)
	await walk(345)
	await pad(JOY_BUTTON_A)
	check(v.mode=="talk" and v.speaker==1,"controller interaction on release")
	await pad(JOY_BUTTON_B)
	check(v.mode=="walk" and not bool(v.notes&2),"dismissed story does not grant token")
	await listen(1)
	await listen(2)
	check(v.mode=="show" and v.slide==0,"porcelain lighting staged only after three stories")
	await key(KEY_ENTER)
	check(v.mode=="show" and v.slide==1,"next scene beat")
	await tap(Village.SKIP.get_center())
	check(v.mode=="walk" and bool(v.notes&64),"touch skips scene; durable closure")
	check(room.time==clock and game._player.position==frozen and game._player.get_hearts()==hp,"combat room stayed frozen")
	await tap(Village.EXIT.get_center())
	check(not paused and game._room==room and not v.visible,"original room instance resumed")
	var original=save.get_data()
	check(original.thread.village_notes==71 and original.thread.room==0,"no village overwrites campaign checkpoint")
	game._return_to_menu(); game._on_continue(); await wait(20)
	check(game.village_notes==71 and game._room.zone==0,"save/continue restores village memories")
	# Simulate the existing chapter unlock; never edit encounter or travel code.
	game.wins=1; game.visited|=2
	game._campaign_room(1,0)
	await wait(15)
	game._player.position=Vector2(132,game._room.ground(132)-1)
	await wait(12)
	await tap(VillageSignCenter())
	check(v.area==1 and v.wx==48 and v.ground_y(48)==180,"touch opens forest from actual HUD")
	await listen(1,true)
	check(bool(v.notes&256),"token returned exactly once")
	await listen(0)
	await listen(2)
	check(v.mode=="show","bridge procession")
	await wait(1150)
	check(v.mode=="walk" and (v.notes&511)==511,"automatic ending and complete memories")
	await pad(JOY_BUTTON_B)
	await key(KEY_M)
	game.journal.region=0
	game.journal._select("visit"); await wait(23)
	check(v.area==0 and v.visible,"map option can revisit unlocked village from another zone")
	await walk(345); await key(KEY_E)
	check("收到了" in v.lines[0],"ferryman acknowledges returned token")
	await key(KEY_ENTER)
	await walk(48)
	await key(KEY_E)
	check(not paused and game._room.zone==1 and game._room.room==0,"village gate returns to actual host, not selected chapter")
	var saved_with_notes:Dictionary=save.get_data()
	var legacy:Dictionary=saved_with_notes.duplicate(true)
	legacy.thread.erase("village_notes")
	check(int(saved_with_notes.thread.village_notes)>0 and save._checksum(legacy)==saved_with_notes.checksum,"legacy v1 core checksum accepts a populated village save without stripping its stored checksum")
	save.write_snapshot(legacy)
	save._refresh_state()
	game._return_to_menu()
	save.write_snapshot(legacy)
	game._on_continue()
	check(game.village_notes==0 and game.wins==1,"pre-village saves load with no invented progress")
	var invalid:Dictionary=legacy.duplicate(true)
	invalid.thread.village_notes=9999
	check(not save._well_formed(invalid),"malformed optional field rejected")
	game._on_start_new()
	check(game.village_notes==0 and game.wins==0,"new game clears side story")
	if game.journal.page!="": game.journal.close()
	# Both streets have two real destinations. The old immediate return and journal-only
	# return were verified above; these crossings use the signs and walk the full street.
	for z in 2:
		game.wins = (1<<z)-1
		game.knot_paths=0
		game.trials=0
		game._campaign_room(z,0)
		if game.journal.page!="": game.journal.close()
		game._player.position=Vector2(132,game._room.ground(132)-1)
		await wait(12)
		await key(KEY_E)
		await walk(v.data.east_gate.x)
		await key(KEY_E)
		check(v.visible and game._room.room==0,"locked village east cannot bypass knots or trial")
		await tap(Village.EXIT.get_center())
		game.knot_paths |= 1<<z
		await key(KEY_E)
		await walk(v.data.east_gate.x)
		await key(KEY_E)
		check(not paused and game._room.room==1 and Village.at_sign(game._room),"east lands at real guardian sign")
		await key(KEY_E)
		check(v.visible and v.entry_side==1 and absf(v.wx-v.data.east_gate.x)<2,"east sign opens east end")
		await walk(v.data.entry_x)
		await key(KEY_E)
		check(not paused and game._room.room==0 and Village.at_sign(game._room),"west returns to outer court sign")
		game._return_to_menu(); game._on_continue(); await wait(12)
		check(game._room.entry==3 and Village.at_sign(game._room),"save resumes at exact village gate")

	game.audio.shutdown(); game.queue_free()
	for i in 12: await process_frame
	print("PASS" if failures==0 else "FAIL"," thread village: ",checks," checks, ",failures," failures")
	quit(1 if failures else 0)

func VillageSignCenter() -> Vector2:
	return game.journal.VISIT.get_center()
