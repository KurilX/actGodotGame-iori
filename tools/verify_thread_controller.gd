extends SceneTree
## Real raw button/axis events (not Input.action_press), through the regular game entry.
const Pad := preload("res://src/ui/controller_input.gd")
const Village := preload("res://src/campaign/village.gd")
class MemorySave extends "res://src/systems/save_system.gd":
	var storage := ""
	func _storage_get() -> String: return storage
	func _storage_set(text: String) -> void: storage = text
	func _storage_remove() -> void: storage = ""

var game
var checks := 0
var failures := 0
var device := 7

func _initialize() -> void: run.call_deferred()

func ticks(count: int) -> void:
	for i in count: await physics_frame

func check(value: bool,note: String) -> void:
	checks += 1
	if not value:
		failures += 1
		print("FAIL controller: ",note)

func button(b: JoyButton,down: bool,n:=3) -> void:
	var e := InputEventJoypadButton.new()
	e.device = device
	e.button_index = b
	e.pressed = down
	Input.parse_input_event(e)
	await ticks(n)

func tap(b: JoyButton,n:=3) -> void:
	await button(b,true)
	await button(b,false,n)

func axis(id: JoyAxis,v: float,n:=3) -> void:
	var e := InputEventJoypadMotion.new()
	e.device = device
	e.axis = id
	e.axis_value = v
	Input.parse_input_event(e)
	await ticks(n)

func key(k: Key) -> void:
	for down in [true,false]:
		var e := InputEventKey.new()
		e.keycode = k
		e.physical_keycode = k
		e.pressed = down
		Input.parse_input_event(e)
		await ticks(3)

func finish() -> void:
	if paused: game.journal.close()
	game.audio.shutdown()
	game.queue_free()
	await ticks(6)
	print("PASS" if failures==0 else "FAIL"," thread controller: ",checks," checks, ",failures," failures")
	quit(0 if failures==0 else 1)

func run() -> void:
	while Input.get_connected_joypads().has(device): device += 1
	print("Connected physical controllers reported by test runtime: ",Input.get_connected_joypads())
	game = preload("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game)
	var save := MemorySave.new()
	game.add_child(save)
	game.save = save
	game._menu.bind_save(save)
	await ticks(5)
	var menu = game._menu
	var journal = game.journal
	check(Pad.layout("Sony DualSense Wireless Controller")=="ps" and Pad.layout("XInput Gamepad")=="xbox" and Pad.layout("unknown")=="generic","family labels or positional fallback")
	await axis(JOY_AXIS_LEFT_Y,.19)
	check(menu._selected==0 and not Pad.pad,"idle stick drift does not navigate or change hints")
	await axis(JOY_AXIS_LEFT_Y,.83)
	check(menu._selected==2 and Pad.pad and Pad.active_device==device,"stick moves once, skips disabled Continue, switches prompts")
	await axis(JOY_AXIS_LEFT_Y,.96,14)
	check(menu._selected==2,"held stick does not race through the menu")
	await axis(JOY_AXIS_LEFT_Y,0)
	await tap(JOY_BUTTON_A)
	check(game._settings.visible,"south selects settings via real title menu")
	var volume: float = game._settings.get_volume()
	await axis(JOY_AXIS_LEFT_X,-.85)
	check(game._settings.get_volume()<volume,"stick adjusts volume")
	await axis(JOY_AXIS_LEFT_X,0)
	await tap(JOY_BUTTON_B)
	check(menu.visible and not game._settings.visible,"east returns to title, no second activation")
	await key(KEY_UP)
	check(not Pad.pad and menu._selected==0,"keyboard takes over navigation and hints")
	await button(JOY_BUTTON_A,true,23)
	check(menu.visible and Pad.pad,"held confirm cannot start and skip in one press")
	await button(JOY_BUTTON_A,false,23)
	check(game.campaign and paused and journal.page=="story" and journal.reel.index==0,"title starts real campaign, first reel kept")
	if not game.campaign:
		await finish()
		return
	await tap(JOY_BUTTON_A,23)
	check(journal.playing and journal.reel.index==1,"south advances one shot")
	await button(JOY_BUTTON_B,true,12)
	check(journal.playing and paused,"skip is release-gated")
	await button(JOY_BUTTON_B,false,22)
	var p = game._player
	check(not paused and not p.is_dashing() and p.is_on_floor(),"reel skip does not dash or jump")
	var x: float = p.position.x
	await axis(JOY_AXIS_LEFT_X,.88,17)
	check(p.position.x>x+2,"analog moves real character")
	await axis(JOY_AXIS_LEFT_X,0)
	await button(JOY_BUTTON_DPAD_LEFT,true,20)
	check(p.velocity.x<0,"d-pad moves left")
	await button(JOY_BUTTON_DPAD_LEFT,false,20)
	await button(JOY_BUTTON_A,true,4)
	check(p.velocity.y<0,"south jumps")
	await button(JOY_BUTTON_A,false,100)
	await button(JOY_BUTTON_B,true,4)
	check(p.is_dashing() and not paused,"east is dash in the field, never pause")
	await button(JOY_BUTTON_B,false,80)
	await tap(JOY_BUTTON_X)
	check(p.state==p.State.ATTACK and not p.is_heavy_attack,"west light attack")
	await ticks(125)
	await tap(JOY_BUTTON_Y)
	check(p.state==p.State.ATTACK and p.is_heavy_attack,"north heavy attack")
	await ticks(140)
	# Use the actual one-way geometry rather than a fake action or platform.
	var rung: Array = game._room.geometry.rungs[0]
	p.position = Vector2(rung[0]+rung[2]*.5,rung[1]-2)
	p.velocity = Vector2.ZERO
	await ticks(20)
	check(p.is_on_floor(),"fixture lands on authored thin platform")
	var floor_y: float = p.position.y
	await axis(JOY_AXIS_LEFT_Y,.9)
	await tap(JOY_BUTTON_A,12)
	check(p.position.y>floor_y+1,"analog down + south drops through one-way floor")
	await axis(JOY_AXIS_LEFT_Y,0)
	await tap(JOY_BUTTON_START,23)
	check(journal.page=="pause" and paused and not journal.keys.is_empty(),"start opens a navigable pause page")
	for i in 3: await tap(JOY_BUTTON_DPAD_DOWN)
	await tap(JOY_BUTTON_A,23)
	check(journal.page=="route" and paused,"gamepad can enter chapter map from pause")
	await tap(JOY_BUTTON_DPAD_RIGHT)
	check(journal.region==1,"right pages to next chapter")
	await tap(JOY_BUTTON_DPAD_LEFT)
	await axis(JOY_AXIS_LEFT_Y,.8)
	check(journal.cursor==2,"map stick moves focused action")
	await axis(JOY_AXIS_LEFT_Y,0)
	# The world atlas is an actual option with 12 navigable chapters.
	for i in 20:
		if journal.keys[journal.cursor][1]=="world": break
		await tap(JOY_BUTTON_DPAD_DOWN)
	await tap(JOY_BUTTON_A,23)
	check(journal.page=="world" and journal.keys.size()==13,"gamepad opens 12-chapter world atlas")
	await axis(JOY_AXIS_LEFT_X,.86)
	await axis(JOY_AXIS_LEFT_X,0)
	await tap(JOY_BUTTON_A,23)
	check(journal.page=="route" and journal.region==1,"world atlas stick and confirm preview a chapter")
	# Hold an attack throughout close; it must be silent after resuming.
	await button(JOY_BUTTON_Y,true)
	await tap(JOY_BUTTON_START,8)
	check(not paused and p.state!=p.State.ATTACK and not p._held("heavy"),"held modal attack suppressed until release")
	await button(JOY_BUTTON_Y,false,20)
	await tap(JOY_BUTTON_BACK,24)
	check(journal.page=="field" and journal.keys.size()==2,"View opens local map with legend and choices")
	await tap(JOY_BUTTON_B,24)
	check(journal.page=="route" and paused,"back from local map opens chapter map")
	await tap(JOY_BUTTON_B,20)
	check(not paused and not p.is_dashing(),"back from route never leaks dash")
	await tap(JOY_BUTTON_LEFT_SHOULDER,24)
	check(journal.page=="manual","shoulder opens combat manual")
	await tap(JOY_BUTTON_START,20)
	# Position the fixture at the authored sign; enter via input, walk to a real NPC.
	var sign_x := Village.sign_x(game._room.zone,game._room.room)
	p.position = Vector2(sign_x,game._room.ground(sign_x)-1)
	p.velocity = Vector2.ZERO
	await ticks(20)
	await tap(JOY_BUTTON_RIGHT_SHOULDER,24)
	check(journal.page=="village","shoulder enters nearby sign")
	if journal.page=="village":
		var v = journal.village
		await axis(JOY_AXIS_LEFT_X,.95)
		for i in 300:
			if v.near_actor()>=0: break
			await physics_frame
		await axis(JOY_AXIS_LEFT_X,0)
		await tap(JOY_BUTTON_A,24)
		check(v.mode=="talk","analog walk then south talks to village NPC")
		await tap(JOY_BUTTON_A,24)
		check(v.slide>0 or v.mode!="talk","south advances actual dialogue")
		if v.mode=="talk": await tap(JOY_BUTTON_B,25)
		await tap(JOY_BUTTON_B,25)
		check(not paused and not p.is_dashing(),"back from village returns to field, no dash")
	# Locked-out action stays paused until explicitly retried.
	game._room.pending = true
	game._room.failed.emit("重试")
	await ticks(24)
	check(journal.page=="failed","failure screen")
	await tap(JOY_BUTTON_DPAD_DOWN)
	await tap(JOY_BUTTON_A,23)
	check(journal.page=="route" and paused,"may inspect route after failure")
	await tap(JOY_BUTTON_START,23)
	check(journal.page=="failed" and paused,"pause shortcut cannot escape pending failure")
	await tap(JOY_BUTTON_A,28)
	check(game.campaign and not paused and journal.page=="","south confirms retry")
	var room = game._room
	game.knot_paths |= 1
	room.knot_paths |= 1
	game._player.position = room.anchor("east")
	room.time = maxf(room.time,1)
	await button(JOY_BUTTON_DPAD_RIGHT,true,8)
	await button(JOY_BUTTON_DPAD_RIGHT,false,10)
	check(game._room!=room,"east exit responds to real d-pad")
	game._return_to_menu()
	await ticks(8)
	check(menu._selected==1 and save.has_save(),"continue is focused with progress")
	await tap(JOY_BUTTON_A,24)
	check(game.campaign and not paused,"pad continues saved campaign")
	Input.joy_connection_changed.emit(device,false)
	await ticks(2)
	check(not Pad.pad and Pad.active_device==-1,"disconnect clears stale device and prompt state")
	await tap(JOY_BUTTON_BACK,25)
	check(Pad.pad and journal.page=="field","next controller input can take over again")
	await key(KEY_ESCAPE)
	check(not Pad.pad and journal.page=="route","keyboard immediately takes back control")
	# The optional --autoplay training room has a separate legacy ability panel.
	game._return_to_menu()
	game._enter_game(false)
	await ticks(32)
	await tap(JOY_BUTTON_LEFT_SHOULDER)
	check(game._panel.is_open() and paused,"training ability panel pauses gameplay")
	await button(JOY_BUTTON_B,true,7)
	check(paused and game._panel.is_open(),"training back remains armed until release")
	await button(JOY_BUTTON_B,false,20)
	check(not paused and not game._panel.is_open() and not game._player.is_dashing(),"training back does not become dash")
	await finish()
