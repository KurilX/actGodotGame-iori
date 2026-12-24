extends SceneTree
## Validate transactions and exercise actual campaign, keyboard, touch and village UI.
const Relics := preload("res://src/campaign/relic_book.gd")
const Visual := preload("res://src/ui/relic_panel.gd")
class MemorySave extends "res://src/systems/save_system.gd":
	var payload := ""
	func _storage_get() -> String: return payload
	func _storage_set(s: String) -> void: payload = s
	func _storage_remove() -> void: payload = ""

var game
var checks := 0
var failures := 0
var frame_budget := 0
func _initialize() -> void: run.call_deferred()
func _process(_delta: float) -> bool:
	frame_budget+=1
	if frame_budget>4100:
		printerr("relic regression timed out")
		quit(2)
	return false

func ck(ok: bool,label: String) -> void:
	checks+=1
	if not ok:
		failures+=1
		printerr("FAIL relics: ",label)

func frames(n: int) -> void:
	for i in n: await physics_frame

func key(code: Key) -> void:
	var e := InputEventKey.new()
	e.keycode = code
	e.pressed = true
	root.push_input(e,true)
	await frames(2)
	e = e.duplicate()
	e.pressed = false
	root.push_input(e,true)
	await frames(24)

func pad(button: JoyButton) -> void:
	var e := InputEventJoypadButton.new()
	e.button_index = button
	e.pressed = true
	root.push_input(e,true)
	await frames(2)
	e = e.duplicate()
	e.pressed = false
	root.push_input(e,true)
	await frames(24)

func tap(at: Vector2) -> void:
	var e := InputEventScreenTouch.new()
	e.index = 1
	e.position = game.journal.get_global_transform_with_canvas()*at
	e.pressed = true
	root.push_input(e,true)
	await frames(2)
	e = e.duplicate()
	e.pressed=false
	root.push_input(e,true)
	await frames(24)

func walk_to(target: Node, at: float, village := false) -> bool:
	var axis := "move_right" if (target.wx if village else target.position.x)<at else "move_left"
	Input.action_press(axis)
	for i in 270:
		await physics_frame
		var value: float = target.wx if village else target.position.x
		if absf(value-at)<4 or (axis=="move_right" and value>=at) or (axis=="move_left" and value<=at): break
	Input.action_release(axis)
	await frames(4)
	return absf((target.wx if village else target.position.x)-at)<25

func verify_anchors() -> void:
	var book := preload("res://src/campaign/book.gd")
	var stage = preload("res://src/campaign/stage.gd").new()
	var box = preload("res://src/campaign/relic_chest.gd").new()
	for zone in 12:
		for room in 2:
			stage.zone=zone
			stage.room=room
			stage.blueprint=book.field(zone,room)
			stage.geometry=stage.blueprint.geometry
			box.place(stage)
			var col: int = floori(box.position.x/float(stage.geometry.cell[0]))
			var on_bed := false
			for bed in stage.geometry.beds:
				if int(bed[0])==col and is_equal_approx(float(bed[2]),box.position.y): on_bed=true
			ck(on_bed,"real excavated floor: "+box.key)
	box.free()
	stage.free()

func screenshot(name: String) -> void:
	var stream := "--relic-captures-stdout" in OS.get_cmdline_user_args()
	if not stream and not "--relic-captures" in OS.get_cmdline_user_args(): return
	await RenderingServer.frame_post_draw
	var dest := "res://.godot/relic-review"
	if not stream: DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(dest))
	var image := root.get_texture().get_image()
	if stream and image!=null and not image.is_empty():
		print("RELIC_PNG ",name," ",Marshalls.raw_to_base64(image.save_png_to_buffer()))
		ck(true,"screenshot "+name)
	else: ck(image!=null and not image.is_empty() and image.save_png(dest+"/"+name+".png")==OK,"screenshot "+name)

func run() -> void:
	preload("res://tools/relic_cases.gd").new().check_transactions(ck)
	verify_anchors()
	game = preload("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game)
	var mem := MemorySave.new()
	game.add_child(mem)
	game.save = mem
	game._menu.bind_save(mem)
	await frames(4)
	await key(KEY_ENTER)
	ck(game.journal.page=="story","normal menu -> story")
	await key(KEY_ESCAPE)
	ck(game.journal.page=="","normal campaign HUD: %s lock=%s"%[game.journal.page,game.journal.lock])
	var p = game._player
	var chest = game.relic_chest
	ck(is_instance_valid(chest) and is_equal_approx(chest.position.y,game._room.ground(chest.position.x,chest.position.y)),"authored floor anchor")
	ck(await walk_to(p,chest.position.x),"starter chest reachable on foot")
	await frames(7)
	ck(chest.can_open(p),"grounded interaction radius: player=%s box=%s on_floor=%s"%[p.position,chest.position,p.is_on_floor()])
	await screenshot("01-field")
	await key(KEY_E)
	ck(chest.opened and game.relics.wallet==6,"keyboard chest transaction")
	await key(KEY_Q)
	ck(game.journal.page=="relics","keyboard opens loadout")
	await tap(Vector2(300,45))
	ck(game.relics.slots==["wind"] and p.get_meta("iori_relic_effects",{}).get("move_scale",1)>1,"touch row sets actual player modifier")
	await screenshot("02-ring")
	await key(KEY_ESCAPE)
	# Enter the actual village from its in-world sign, then interact at the stall.
	var sx: float = game.journal.Village.sign_x(0,0)
	ck(await walk_to(p,sx),"return to village sign on foot")
	await frames(8)
	await key(KEY_E)
	ck(game.journal.page=="village","actual campaign-to-village link")
	var v = game.journal.village
	ck(await walk_to(v,Visual.STALL_X,true),"village stall reachable on foot")
	await frames(2)
	await key(KEY_E)
	ck(game.journal.page=="relic_shop","merchant in village scene")
	await tap(Vector2(290,45))
	ck(game.relics.wallet==0 and "coil" in game.relics.owned,"first village shop purchase")
	await tap(Vector2(290,68))
	ck(game.journal.keys[game.journal.cursor][1]=="buy:purse" and game.journal.relic_note==Visual.RESULT.poor,"tap moves description focus and explains insufficient funds")
	await tap(Vector2(290,45))
	ck(game.relics.wallet==0 and game.journal.relic_note==Visual.RESULT.owned,"touch purchase duplicate rejected")
	await screenshot("03-shop")
	await key(KEY_ESCAPE)
	ck(game.journal.page=="village" and v.visible and absf(float(v.wx)-Visual.STALL_X)<6,"back preserves village and position")
	game.journal.close()
	game._return_to_menu()
	var fresh := MemorySave.new()
	fresh.payload = mem.payload
	game.add_child(fresh)
	game.save = fresh
	game._menu.bind_save(fresh)
	ck(fresh.has_save(),"new save service recovers serialized snapshot")
	game._on_continue()
	await frames(4)
	ck(game.relic_chest.opened and game.relics.slots==["wind"] and game.relics.wallet==0 and "coil" in game.relics.owned,"save reload retains wallet/chest/slots")
	await pad(JOY_BUTTON_START)
	ck(game.journal.page=="pause","gamepad opens pause")
	for _i in 3: await pad(JOY_BUTTON_DPAD_DOWN)
	await pad(JOY_BUTTON_A)
	ck(game.journal.page=="relics","gamepad reaches equipment via pause menu")
	await pad(JOY_BUTTON_A)
	ck(not "wind" in game.relics.slots,"gamepad unequips highlighted relic")
	await pad(JOY_BUTTON_A)
	ck("wind" in game.relics.slots,"gamepad re-equips highlighted relic")
	await pad(JOY_BUTTON_B)
	ck(game.journal.page=="","gamepad returns route to combat")
	if not game._touch.is_touch_mode(): game._touch.toggle()
	await frames(4)
	var at := Visual.wheel_center(true)
	for btn in game._touch._buttons:
		var center: Vector2 = game._touch._button_center(btn)
		ck(at.distance_to(center)>30.+float(btn.r)*1.15,"wheel outside touch buffer: "+str(btn.id))
	await tap(at)
	ck(game.journal.page=="relics","mobile wheel opens by touch without movement")
	game.journal.close()
	await screenshot("04-touch")
	game.audio.shutdown()
	game.queue_free()
	await frames(4)
	print("RELIC RESULTS: ",checks-failures,"/",checks,"; failed=",failures)
	quit(1 if failures else 0)
