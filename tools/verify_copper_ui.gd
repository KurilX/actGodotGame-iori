extends SceneTree
## Run with --headless --fixed-fps 120 --script res://tools/verify_copper_ui.gd.
## Drives real Bootstrap / Journal input while using an isolated in-memory save.
class MemorySave extends "res://src/systems/save_system.gd":
	var value := ""
	func _storage_get() -> String: return value
	func _storage_set(text: String) -> void: value = text
	func _storage_remove() -> void: value = ""

var game: Node
var journal: Control
var store: MemorySave
var total := 0
var failed := 0

func _initialize() -> void: run.call_deferred()
func frames(n: int) -> void:
	for i in n: await physics_frame

func check(ok: bool,note: String) -> void:
	total += 1
	if not ok:
		failed += 1
		printerr("FAIL COPPER UI ",note)

func key(code: Key) -> void:
	for down in [true,false]:
		var e := InputEventKey.new()
		e.keycode=code
		e.pressed=down
		root.push_input(e,true)
		await frames(3)

func pad(code: JoyButton,down: bool) -> void:
	var e := InputEventJoypadButton.new()
	e.button_index=code
	e.pressed=down
	root.push_input(e,true)
	await frames(3)

func point(c: Control,at: Vector2,down: bool,finger: int = -1) -> void:
	var pos := c.get_global_transform_with_canvas()*at
	if finger>=0:
		var e := InputEventScreenTouch.new()
		e.index=finger
		e.pressed=down
		e.position=pos
		root.push_input(e,true)
	else:
		var e := InputEventMouseButton.new()
		e.button_index=MOUSE_BUTTON_LEFT
		e.pressed=down
		e.position=pos
		e.global_position=pos
		root.push_input(e,true)
	await frames(3)

func click(c: Control,at: Vector2,finger := -1) -> void:
	await point(c,at,true,finger)
	await point(c,at,false,finger)

func option(action: String,finger := -1) -> void:
	for item in journal.keys:
		if item[1]==action:
			await click(journal,item[0].get_center(),finger)
			return
	check(false,"button not available: "+action)

func button_center(id: String) -> Vector2:
	var touch: Control = game._touch
	for b in touch._buttons:
		if b.id==id: return touch._button_center(b)
	return Vector2.ZERO

func run() -> void:
	root.size=Vector2i(480,270)
	game=preload("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game)
	store=MemorySave.new()
	game.add_child(store)
	game.save=store
	game._menu.bind_save(store)
	journal=game.journal
	await frames(4)
	check(game._menu.visible,"default unchanged main menu")
	await key(KEY_ENTER)
	await frames(24)
	check(game.campaign and paused and journal.page=="story","actual new journey enters story")
	await click(journal,journal.NEXT.get_center(),0)
	check(journal.reel.index==1 and paused,"touch advances story without leaking movement")
	await frames(24)
	await key(KEY_ESCAPE)
	check(not paused and store.has_save(),"skip resumes and saves")

	await key(KEY_F2)
	check(game._touch.visible and game._touch._buttons.size()==7,"seven native touch controls, including drop")
	var attack := button_center("attack")
	await point(game._touch,attack,true,1)
	await point(game._touch,attack,true,2)
	await point(game._touch,button_center("left"),true,3)
	check(game._touch._touch_map.size()==3,"three touches routed to two actions")
	await point(game._touch,attack,false,1)
	check(game._touch._touch_map.size()==2 and game._touch._buttons[4].pressed,"lifting one touch keeps other touch on same control")
	var sb: AudioStream = game.audio._bgm_player.stream
	await key(KEY_ESCAPE)
	await frames(24)
	check(paused and journal.page=="pause","Esc opens dedicated pause")
	check(not game._touch.visible and game._touch._touch_map.is_empty() and not Input.is_action_pressed("attack") and not Input.is_action_pressed("move_left"),"pause releases and conceals touch actions")
	check(game._combo._modal_covered and not game._room.can_process(),"modal hides combo and freezes the world")
	check(game.audio._bgm_player.stream==sb,"pause preserves the current soundtrack instead of changing cue")
	await option("field",8)
	await frames(24)
	check(journal.page=="field" and paused,"touch pause choice opens local room")
	await option("route",9)
	await frames(24)
	check(journal.page=="route" and journal.region==game._room.zone,"map opens real chapter navigation")
	await option("world",10)
	await frames(24)
	check(journal.page=="world" and journal.keys.size()==13,"world map shows all twelve real chapters")
	var doors: Dictionary = journal._world_doors()
	check(doors.has(Vector2i(0,2)) and not doors.has(Vector2i(0,11)),"world chart traces real non-linear cross-chapter connections")
	check(journal._world_passable(1,0,doors[Vector2i(0,1)]) and not journal._world_passable(0,1,doors[Vector2i(0,1)]),"atlas distinguishes outbound boss gate from open return")
	await option("chapter2",11)
	await frames(24)
	check(journal.page=="route" and journal.region==2 and game._room.zone!=2,"world chart previews destination without teleporting")
	await key(KEY_LEFT)
	await key(KEY_LEFT)
	var grade: int = game.chapter_light_grade
	await option("light")
	check(game.chapter_light_grade==(grade+1)%3,"existing lighting control")
	var shake: bool = game.shake_on
	await option("shake")
	check(game.shake_on!=shake,"existing camera control")
	var bus := AudioServer.get_bus_index("BGM")
	var mute := AudioServer.is_bus_mute(bus)
	await option("sound")
	check(AudioServer.is_bus_mute(bus)!=mute,"existing BGM control")
	await option("sound")
	await key(KEY_ESCAPE)
	check(not paused and game._touch.visible and not game._combo._modal_covered,"resume restores inputs and combo")
	await key(KEY_M)
	await frames(24)
	check(journal.page=="route","M keeps original chapter map entry")
	await key(KEY_RIGHT)
	check(journal.region==1,"chapter map keyboard navigation")
	await key(KEY_ESCAPE)
	await pad(JOY_BUTTON_B,true)
	check(not paused and journal.page=="","east face button does not open pause during combat")
	await pad(JOY_BUTTON_B,false)
	await pad(JOY_BUTTON_START,true)
	await pad(JOY_BUTTON_START,false)
	await frames(24)
	check(journal.page=="pause" and paused,"Start opens pause")
	await pad(JOY_BUTTON_A,true)
	check(paused and journal.page=="pause","holding confirm cannot leak jump into gameplay")
	await pad(JOY_BUTTON_A,false)
	check(not paused and journal.page=="","confirm release resumes")
	await key(KEY_M)
	await frames(24)
	await option("visit")
	await frames(24)
	var village: Control = journal.village
	check(journal.page=="village" and village.visible,"chapter map opens actual village")
	village.wx=160
	await key(KEY_E)
	await frames(20)
	check(village.mode=="talk" and village.lines.size()==2,"physical NPC interaction retrieves actual lines")
	await click(village,village.ACT.get_center(),12)
	await frames(20)
	check(village.slide==1,"village dialogue touch advances")
	await click(village,village.ACT.get_center(),13)
	await frames(20)
	check(village.mode=="walk" and bool(game.village_notes&1),"completed NPC dialogue records progress")
	await click(village,village.EXIT.get_center(),14)
	check(not paused and not village.visible and game._touch.visible,"village exit restores world/touch")
	await key(KEY_ESCAPE)
	await frames(24)
	await option("menu")
	await frames(6)
	check(game._menu.visible and store.has_save(),"pause returns to unchanged main menu with valid save")
	game.audio.shutdown()
	game.queue_free()
	await frames(10)
	print(("PASS" if failed==0 else "FAIL")+" Copper UI: %d/%d"%[total-failed,total])
	quit(0 if failed==0 else 1)
