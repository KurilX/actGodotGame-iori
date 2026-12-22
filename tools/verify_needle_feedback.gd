extends SceneTree
## Exercises the actual boot + campaign, using isolated test data only.
## Give -- --feedback-capture after the engine options to save real renderer frames.
var game
var stage
var p
var fx
var failed := 0
var checked := 0
var capture := false
var snaps := {}
var out := ""
var reel := false
var rolling := ""
var frame_no := 0
var tick_no := 0
func record_frame() -> void:
	if rolling=="": return
	tick_no+=1
	if tick_no%4!=0: return
	var im := root.get_texture().get_image()
	if im==null or im.is_empty(): return
	# 960x540 verification window: keep original game pixels; crop the empty side.
	var x := 295 if rolling=="04-break" else 32
	var crop := im.get_region(Rect2i(x,210,440,220))
	crop.save_png(out.path_join("%s-%03d.png"%[rolling,frame_no]))
	frame_no+=1


func _initialize() -> void: run.call_deferred()

func test(v: bool,s: String) -> void:
	checked += 1
	if not v:
		failed += 1
		printerr("FAIL ",s)

func frames(n: int) -> void:
	for i in n: await physics_frame

func snap(tag: String) -> void:
	if not capture or snaps.has(tag): return
	snaps[tag] = true
	await RenderingServer.frame_post_draw
	var im := root.get_texture().get_image()
	test(im!=null and not im.is_empty() and im.save_png(out.path_join(tag+".png"))==OK,"capture "+tag)

func freeze_enemies() -> void:
	for e in get_nodes_in_group("enemy"):
		if e!=stage.boss:
			e.position.x += 7000
			e.set_physics_process(false)

func attach_room(z: int,r: int) -> void:
	game._campaign_room(z,r)
	stage = game._room
	p = game._player
	fx = stage.feedback
	if game.journal.page!="": game.journal.close()
	await frames(6)
	stage.eye.reset_smoothing()

func swing(action: String,until_kind: String,tag: String) -> void:
	var before: int=fx.contact_serial
	var before_swing: int=fx.swing_serial
	if reel:
		rolling=tag;frame_no=0;tick_no=0
		await frames(14)
	Input.action_press(action)
	for i in 150:
		await physics_frame
		if fx.swing_serial>before_swing and until_kind=="miss" and fx.age>fx.span*.58 and fx.age<fx.span:
			await snap(tag)
			break
		if fx.contact_serial>before and fx.last_contact==until_kind:
			await frames(3)
			await snap(tag)
			break
	Input.action_release(action)
	await frames(38)
	rolling=""
	await frames(142)

func run() -> void:
	capture = "--feedback-capture" in OS.get_cmdline_user_args()
	reel = "--feedback-reel" in OS.get_cmdline_user_args()
	if reel: RenderingServer.frame_post_draw.connect(record_frame)
	out = ProjectSettings.globalize_path("res://.godot/needle-feedback-captures")
	if capture or reel: DirAccess.make_dir_recursive_absolute(out)
	game = preload("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game)
	game.preview=true # no save writes
	await frames(3)
	test(game._menu.visible,"project launches into main menu")
	await attach_room(0,0)
	freeze_enemies()
	var dummy
	for node in stage.get_children():
		if node.get_script()==preload("res://src/world/training_dummy.gd"): dummy=node
	test(is_instance_valid(dummy),"chapter 1 training dummy")
	if not is_instance_valid(dummy): quit(1);return
	var sx: float=dummy.position.x
	p.position=Vector2(sx-68,stage.ground(sx-68)-1)
	await frames(20)
	var v: int=fx.voice_serial
	var n: int=fx.contact_serial
	await swing("attack","miss","01-air")
	test(fx.contact_serial==n and fx.voice_serial==v and fx.swing_serial==1,"empty swing: thread, no contact voice or impact")
	var pos: Vector2=dummy.position
	p.position=pos-Vector2(18,0); p.facing=1; stage.eye.reset_smoothing()
	var hp: int=dummy.hp
	await swing("attack","light","02-stitch")
	test(dummy.hp<hp and fx.last_contact=="light" and fx.last_voice=="needle","light hit actual dummy")
	test(fx.voice_serial==v+1,"one contact voice")
	test(absf(fx.last_point.x-pos.x)<16 and fx.last_point.y<pos.y,"impact near actual overlap")
	v=fx.voice_serial;n=fx.swing_serial
	p.position=dummy.position+Vector2(25,0); p.facing=-1; stage.eye.reset_smoothing()
	await swing("heavy","heavy","03-weft")
	test(fx.side==-1 and fx.pattern>=4 and fx.swing_serial==n+1,"mirrored heavy: ghost event ignored")
	test(fx.last_contact=="heavy" and fx.voice_serial==v+1 and fx.last_voice=="hammer","heavy speaks once")
	# Full directional paths stay inside a copy of the active hit rectangle.
	var bounds:=Rect2(0,0,40,42)
	var paths: Array = []
	for j in 7:
		fx.pattern=j
		var samples:=PackedVector2Array()
		for k in 11:
			fx.side=1
			var right: Vector2=fx._path(k/10.0,bounds)
			fx.side=-1
			var left: Vector2=fx._path(k/10.0,bounds)
			test(right.x>=0 and right.x<=40 and right.y>=0 and right.y<=42 and absf(right.x+left.x-40)<=1 and right.y==left.y,"contact rectangle / mirrored")
			samples.append(right)
		test(not paths.has(samples),"each segment has its own path")
		paths.append(samples)
	# A single slash through two hurtboxes still gets two marks but one voice.
	var other=preload("res://src/world/training_dummy.gd").new()
	stage.add_child(other);other.position=dummy.position
	p.position=dummy.position-Vector2(18,0);p.facing=1
	v=fx.voice_serial;n=fx.contact_serial
	Input.action_press("attack")
	for i in 60:
		await physics_frame
		if fx.contact_serial>=n+2:break
	Input.action_release("attack")
	test(fx.contact_serial==n+2 and fx.voice_serial==v+1,"multi-target slash: two marks, only one voice")
	await frames(160)
	await attach_room(0,3)
	var boss=stage.boss
	test(is_instance_valid(boss),"actual first boss")
	# Fix the encounter timing, not the hit event: the player's bound action still
	# has to open its hitbox, overlap the boss, deplete posture and emit the break.
	boss.set_physics_process(false)
	boss.armor=27; boss.break_cd=0; boss.beat=boss.Beat.TELL; boss.move="扫"; boss.shift=false
	boss.position=stage.point(3)
	p.position=boss.position-Vector2(30,0); p.facing=1
	stage.eye.reset_smoothing();await frames(12)
	n=fx.contact_serial;v=fx.voice_serial
	await swing("heavy","break","04-break")
	test(boss.beat==boss.Beat.STUN and boss.break_cd>0,"real boss entered armor break")
	test(fx.last_contact=="break" and fx.last_voice=="fracture" and fx.contact_serial==n+1 and fx.voice_serial==v+1,"break replaces ordinary hit, no doubled audio")
	await attach_room(0,0)
	freeze_enemies()
	for node in stage.get_children():
		if node.get_script()==preload("res://src/world/training_dummy.gd"): dummy=node
	game.journal.open("route")
	game.journal._select("shake")
	test(not stage.eye.allow_shake and fx.quiet(),"existing in-game switch enables reduced feedback")
	game.journal.close()
	p.position=dummy.position-Vector2(18,0); p.facing=1;stage.eye.reset_smoothing()
	hp=dummy.hp
	await swing("heavy","heavy","05-soft")
	test(dummy.hp<hp and fx.last_contact=="heavy" and fx.voice_serial==1,"reduced visuals preserve hit and sound")
	test(stage.eye.power==0 and stage.eye.offset.is_zero_approx(),"reduced setting cancels all shake")
	if reel: RenderingServer.frame_post_draw.disconnect(record_frame)
	game.audio.shutdown()
	game.queue_free()
	await frames(6)
	print("PASS needle feedback: ",checked," checks; failures=",failed," captures=",snaps.size())
	quit(1 if failed else 0)
