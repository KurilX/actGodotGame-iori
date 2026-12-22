extends SceneTree
## Drive real bootstrap via keyboard, controller, pointer, and touch; no disk saves.
class MemorySave extends "res://src/systems/save_system.gd":
	var value := ""
	func _storage_get() -> String: return value
	func _storage_set(text: String) -> void: value = text
	func _storage_remove() -> void: value = ""

var game: Node
var save: MemorySave
var menu: Control
var checks := 0
var failures := 0

func _initialize() -> void: run.call_deferred()

func frames(n: int) -> void:
	for i in n: await physics_frame

func check(result: bool,note: String) -> void:
	checks += 1
	if not result:
		failures += 1
		print("FAIL UI ",note)

func key(code: Key) -> void:
	for down in [true,false]:
		var e := InputEventKey.new()
		e.keycode = code
		e.pressed = down
		Input.parse_input_event(e)
		await frames(2)

func pad(code: JoyButton) -> void:
	for down in [true,false]:
		var e := InputEventJoypadButton.new()
		e.button_index = code
		e.pressed = down
		Input.parse_input_event(e)
		await frames(2)

func point(c: Control,local: Vector2,finger: bool) -> void:
	var at := c.get_global_transform_with_canvas()*local
	for down in [true,false]:
		if finger:
			var e := InputEventScreenTouch.new()
			e.position = at
			e.index = 0
			e.pressed = down
			root.push_input(e,true)
		else:
			var e := InputEventMouseButton.new()
			e.button_index = MOUSE_BUTTON_LEFT
			e.position = at
			e.global_position = at
			e.pressed = down
			root.push_input(e,true)
		await frames(3)

func run() -> void:
	game = preload("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game)
	save = MemorySave.new()
	game.add_child(save)
	game.save = save
	menu = game._menu
	menu.bind_save(save)
	await frames(4)
	check(menu.visible and menu._selected==0 and not menu._available(1),"empty menu begins at new")
	await key(KEY_DOWN)
	check(menu._selected==2,"keyboard skips disabled continue")
	await pad(JOY_BUTTON_A)
	check(game._settings.visible,"pad confirms selected settings")
	var v: float = game._settings.get_volume()
	await pad(JOY_BUTTON_DPAD_LEFT)
	check(game._settings.get_volume()<v,"pad changes settings volume")
	await pad(JOY_BUTTON_B)
	check(not game._settings.visible and menu.visible,"settings pad back")
	await key(KEY_I)
	check(menu._import_open and menu._import_box.has_focus(),"import has actual LineEdit keyboard focus")
	await key(KEY_ENTER)
	check(menu._import_open and menu._import_msg=="存档码为空","empty import stays open")
	menu._import_box.text = "invalid-save-format"
	await point(menu,menu.OK.get_center(),false)
	check(menu._import_open and not menu._import_ok,"invalid archive remains open")
	await key(KEY_ESCAPE)
	check(not menu._import_open,"import keyboard cancel")
	await point(menu,menu._save_rect(1).get_center(),true)
	check(menu._import_open,"touch opens import from bottom row")
	await pad(JOY_BUTTON_B)
	check(not menu._import_open,"import pad cancel")
	await point(menu,menu._btn_rect(0).get_center(),false)
	await frames(24)
	check(game.campaign and paused and game.journal.page=="story","mouse opens new journey and story")
	if not game.campaign:
		quit(1)
		return
	var reel = game.journal.reel
	var duration: float = reel.duration()
	var duration_frames := int(ceil(duration*Engine.physics_ticks_per_second))+35
	await frames(duration_frames)
	check(paused and reel.index==1,"story auto-advances without handing input back early")
	await point(game.journal,game.journal.NEXT.get_center(),true)
	check(not paused and save.has_save(),"touch continues and retains save")
	var code := save.export_payload()
	game._return_to_menu()
	await frames(3)
	check(menu._selected==1 and menu._available(1),"saved menu focuses continue")
	var start_data := save.value
	await point(menu,menu._btn_rect(0).get_center(),true)
	check(menu._confirm=="new" and menu._cancel_focused,"overwrite prompt defaults to cancel")
	await key(KEY_ENTER)
	check(menu.visible and menu._confirm=="" and save.value==start_data,"default cancel protects progress")
	await point(menu,menu._save_rect(2).get_center(),false)
	check(menu._confirm=="clear","mouse opens confirm clear")
	await point(menu,menu.CANCEL.get_center(),true)
	check(menu._confirm=="" and save.value==start_data,"touch cancel protects progress")
	await point(menu,menu._save_rect(2).get_center(),true)
	await key(KEY_LEFT)
	await pad(JOY_BUTTON_A)
	check(not save.has_save() and not menu._available(1),"explicit pad confirmation clears")
	await point(menu,menu._save_rect(1).get_center(),false)
	menu._import_box.text = code
	await point(menu,menu.OK.get_center(),true)
	check(save.has_save() and not menu._import_open and menu._selected==1,"valid import returns to saved menu")
	await point(menu,menu._save_rect(0).get_center(),true)
	check(menu._import_ok,"copy button reaches saved archive action")
	await point(menu,menu._btn_rect(1).get_center(),true)
	await frames(24)
	check(game.campaign and game.journal.page=="","continue loads without replaying introduction")
	if failures>0 and not game.campaign:
		quit(1)
		return
	for full in [false,true]:
		game.preview = true
		game._campaign_room(11,3)
		game.trials = 4095 if full else 0
		game.journal.open("ending")
		await frames(25)
		await pad(JOY_BUTTON_A)
		check(game.journal.playing and game.journal.reel.index==1,"ending goes to second shot via pad")
		await frames(25)
		await key(KEY_ESCAPE)
		check(paused and game.journal.page=="ending" and not game.journal.playing,"ending skip preserves final choice")
		await frames(30)
		var choices: Array = game.journal.keys
		check(choices.size()==2 and choices[0][1]=="route" and choices[1][1]=="menu","both ending actions present")
		await point(game.journal,Vector2(182,181) if not full else Vector2(296,181),false)
		check((paused and game.journal.page=="route") if not full else menu.visible,"ending choice uses actual handler")
		if paused: game.journal.close()
	game.audio.shutdown()
	game.queue_free()
	await frames(4)
	print("PASS journal UI: ",checks," checks, ",failures," failures")
	quit(0 if failures==0 else 1)
