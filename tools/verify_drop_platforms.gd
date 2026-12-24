extends SceneTree
## Actual bootstrap, player, authored room and collision solver. Fixtures choose a
## starting position only; all descents, jumps, landings and retests use raw input.
const Stage := preload("res://src/campaign/stage.gd")
const Book := preload("res://src/campaign/book.gd")
const Pad := preload("res://src/ui/controller_input.gd")
var game
var p
var checks := 0
var failures := 0
func _initialize() -> void: run.call_deferred()
func ticks(n: int) -> void:
	for i in n: await physics_frame
func check(ok: bool, msg: String) -> void:
	checks += 1
	if not ok: failures += 1; print("FAIL drop: ",msg)
func key(k: Key,pressed: bool) -> void:
	var e := InputEventKey.new()
	e.keycode=k; e.physical_keycode=k; e.pressed=pressed
	Input.parse_input_event(e)
func button(k: JoyButton,pressed: bool) -> void:
	var e:=InputEventJoypadButton.new()
	e.device=7; e.button_index=k; e.pressed=pressed
	Input.parse_input_event(e)
func touch(id: String,idx: int,pressed: bool) -> void:
	var layer=game._touch
	var b: Dictionary=layer._buttons.filter(func(entry):return entry.id==id)[0]
	var ev:=InputEventScreenTouch.new()
	ev.index=idx; ev.pressed=pressed
	ev.position=layer.get_global_transform_with_canvas()*layer._button_center(b)
	root.push_input(ev,true)
func place(at: Vector2) -> void:
	p.position=at-Vector2(0,2)
	p.velocity=Vector2.ZERO
	await ticks(30)
func chord(k: Key) -> void:
	key(k,true);key(KEY_SPACE,true)
	await ticks(8)
	key(KEY_SPACE,false);key(k,false)
	await ticks(75)
func isolate() -> void:
	var s=game._room
	p=s.player
	s.set_physics_process(false)
	s.machine.set_physics_process(false)
	for d in s.machine.decks: d.collision_layer=0
	for e in get_nodes_in_group("enemy"): e.set_physics_process(false)
	p._invuln=999
func run() -> void:
	game=preload("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game)
	game.preview=true
	game._campaign_room(0,0)
	isolate()
	var s=game._room
	var r: Array=s.geometry.rungs[0]
	var at:=Vector2(r[0]+r[2]*.5,r[1])
	var y2:=float(s.geometry.rungs[1][1])
	for k in [KEY_S,KEY_DOWN]:
		await place(at)
		check(p.drop_support.ready,"real opening shaft: contextual hint")
		await chord(k)
		check(p.is_on_floor() and absf(p.position.y-y2)<1,"keyboard lands exactly one rung: "+str(k))
		check(p.get_collision_exceptions().is_empty(),"restore upper surface")
	# Release is required for each layer. Jumping from the lower rung can return
	# through the upper grate and land on it again.
	key(KEY_SPACE,true)
	await ticks(80)
	key(KEY_SPACE,false)
	await ticks(30)
	check(p.is_on_floor() and absf(p.position.y-at.y)<1,"upper grate can support the returning jump")
	key(KEY_DOWN,true);key(KEY_SPACE,true)
	await ticks(135)
	check(p.is_on_floor() and absf(p.position.y-y2)<1,"holding jump does not cascade through the shaft")
	key(KEY_DOWN,false);key(KEY_SPACE,false);await ticks(4)
	# Coplanar lip (mixed supports): the grate overlaps the adjoining stone by
	# one pixel by design. Standing astride it must not promise a drop into rock.
	await place(Vector2(r[0]+3,r[1]))
	check(not p.drop_support.ready,"shared stone edge: no misleading prompt")
	await chord(KEY_S)
	check(absf(p.position.y-at.y)<1 and p.get_collision_exceptions().is_empty(),"stone edge cannot be punched through")
	await place(Vector2(r[0]-13,r[1]))
	check(not p.drop_support.ready,"solid stair receives no drop prompt")
	await chord(KEY_DOWN)
	check(absf(p.position.y-at.y)<1,"solid stair remains solid")
	# Include both inputs delivered together, not just a key held several ticks early.
	await place(at)
	button(JOY_BUTTON_DPAD_DOWN,true);button(JOY_BUTTON_A,true)
	await ticks(8)
	button(JOY_BUTTON_A,false);button(JOY_BUTTON_DPAD_DOWN,false);await ticks(70)
	check(p.is_on_floor() and absf(p.position.y-y2)<1 and Pad.pad,"gamepad d-pad + south via InputMap")
	await place(at)
	game._touch.visible=true
	touch("down",2,true);touch("jump",3,true);await ticks(6)
	check(Input.is_action_pressed("drop_down") and Input.is_action_pressed("jump"),"simultaneous touches hit the actual controls")
	touch("jump",3,false);touch("down",2,false);await ticks(72)
	check(absf(p.position.y-y2)<1 and p.is_on_floor(),"touch lands one layer below")
	check(game.journal.drop_controls().contains("点跳"),"touch-specific help")
	game._touch.visible=false
	await place(at)
	p.position=at-Vector2(0,7);p.velocity=Vector2.DOWN*140
	await ticks(2)
	key(KEY_S,true);key(KEY_SPACE,true);await ticks(10)
	key(KEY_S,false);key(KEY_SPACE,false);await ticks(70)
	check(absf(p.position.y-y2)<1,"slightly early chord survives landing buffer")
	# Test the formerly untagged silk scene independently of map naming.
	var silk:=preload("res://src/campaign/bridge.gd").new()
	silk.position=at-Vector2(0,26)
	s.add_child(silk)
	await place(silk.position)
	check(p.drop_support.ready,"temporary silk uses its actual one-way shape")
	await chord(KEY_S)
	check(absf(p.position.y-at.y)<1,"drops from silk onto real grate")
	# Actual mechanism deck from the campaign deck builder. A flush parked lift
	# must not offer passage; once raised, a drop lands on the solid stone below.
	var stone_at:=Vector2(r[0]-13,r[1])
	s.machine._deck(stone_at-Vector2(0,3),40)
	var deck: AnimatableBody2D=s.machine.decks.back()
	await place(stone_at-Vector2(0,3))
	check(not p.drop_support.ready,"docked lift over solid stone is not a passage")
	deck.position=stone_at-Vector2(0,28)
	await ticks(3)
	await place(deck.position)
	check(p.drop_support.ready,"raised mechanism deck becomes droppable")
	await chord(KEY_S)
	check(absf(p.position.y-stone_at.y)<1 and p.get_collision_exceptions().is_empty(),"raised deck drops to stone without leaving a mask disabled")
	# The bundled Web font (not a desktop font fallback) must cover new hints.
	var font=preload("res://src/ui/game_font.gd").get_font()
	for glyph in "下穿一层按住左侧下键点跳向或空格形标记可":
		check(font.has_char(glyph.unicode_at(0)),"bundled CJK font: "+glyph)
	# Audit the complete data ↔ collider contract and physically sample an actual
	# shaft in every room. Villages are modal walk/dialogue scenes, not jump rooms.
	var total:=0
	for id in 48:
		game._campaign_room(id/4,id%4)
		isolate()
		s=game._room
		var g: Dictionary=s.geometry
		check(s.grates.size()==g.rungs.size(),"render/collision set %d"%id)
		var actual:={}
		for n in s.get_children():
			if not n is StaticBody2D or n.get_child_count()!=1:continue
			var c=n.get_child(0) as CollisionShape2D
			if c!=null and c.one_way_collision:
				actual[Rect2(n.position-c.shape.size*.5,c.shape.size)]=true
		check(actual==s.grates,"drawn markers equal physical one-way shapes %d"%id)
		total+=actual.size()
		var a: Array=g.rungs[0]
		var origin:=Vector2(a[0]+a[2]*.5,a[1])
		await place(origin)
		check(p.drop_support.ready,"room %d first grate accessible"%id)
		await chord(KEY_S)
		check(absf(p.position.y-float(g.rungs[1][1]))<1 and p.is_on_floor(),"actual single-layer landing %d"%id)
	check(total==2373,"authored grates in the present 48-room atlas")
	print("DROP AUDIT: ",total," authored grates, 48 campaign rooms")
	game.audio.shutdown()
	game.queue_free()
	await ticks(12)
	print("PASS" if failures==0 else "FAIL"," drop platforms: ",checks," checks, ",failures," failures")
	quit(0 if failures==0 else 1)
