extends SceneTree
## Exercise the real campaign player on its normal input & damage paths.
## No save writes. A separate player tests defeat's last pose without delaying
## the real campaign failure/retry overlay to display an animation.
var game
var p
var sprite: AnimatedSprite2D
var seen := {}
var checks := 0
var failures := 0

func _initialize() -> void:
	run.call_deferred()

func expect(ok: bool, note: String) -> void:
	checks += 1
	if not ok:
		failures += 1
		printerr("FAIL ", note)

func observe() -> void:
	var clip := String(sprite.animation)
	if not seen.has(clip):
		seen[clip] = {}
	seen[clip][sprite.frame] = true

func ticks(n: int) -> void:
	for i in n:
		await physics_frame
		observe()

func run() -> void:
	game = load(ProjectSettings.get_setting("application/run/main_scene")).instantiate()
	root.add_child(game)
	game.preview = true
	game._campaign_room(0, 0)
	p = game._room.player
	sprite = p.get_node("Visual/AnimatedSprite2D")
	for foe in get_nodes_in_group("enemy"):
		foe.set_physics_process(false)
		foe.global_position = Vector2(4000,4000)
	var counts := {"idle":8,"run":8,"jump":6,"land":6,"dash":4,"gain":6,"hurt":4,"defeat":5}
	for clip: String in counts:
		var frames := sprite.sprite_frames
		expect(frames.get_frame_count(clip) == counts[clip], clip+" frame count")
		var unique := {}
		for i in int(counts[clip]):
			var path := "res://art/characters/ori/frames/ori_%s_%d.png" % [clip,i]
			var tex := frames.get_frame_texture(clip,i)
			expect(tex != null and tex.resource_path == path and tex.get_size() == Vector2(300,300), path+" binding")
			var raw := FileAccess.get_file_as_bytes(path)
			unique[raw.hex_encode().sha256_text()] = true
			var img := Image.new()
			expect(img.load_png_from_buffer(raw) == OK, path+" decode")
			var box := img.get_used_rect()
			expect(box.position.x > 0 and box.end.x < 300 and box.end.y <= 297 and box.size.y >= 120, path+" margins")
		expect(unique.size() == int(counts[clip]),clip+" no duplicate cells")
	expect(sprite.scale.is_equal_approx(Vector2(80.0/300.0,80.0/300.0)),"original sprite scale")
	await ticks(175)
	expect(seen.get("idle",{}).size() == 8,"eight-frame breathing loop")
	var x0: float = p.position.x
	Input.action_press("move_right")
	await ticks(85)
	expect(seen.get("run",{}).size() == 8 and p.position.x > x0,"right input traverses all stride phases")
	Input.action_release("move_right")
	await ticks(20)
	Input.action_press("move_left")
	await ticks(4)
	expect(sprite.flip_h,"left input mirrors character")
	Input.action_release("move_left")
	await ticks(20)
	seen.erase("jump");seen.erase("land")
	Input.action_press("jump")
	await ticks(38)
	Input.action_release("jump")
	await ticks(50)
	expect(seen.get("jump",{}).size() == 6, "ascent and descent sample six different cells")
	expect(seen.get("land",{}).size() >= 3 and sprite.animation == &"idle","impact compresses and recovers inside original landing timer")
	# Actual API used by the pickup paths, then dash input interrupts it.
	p.play_gain_anim()
	await ticks(106)
	expect(seen.get("gain",{}).size() == 6 and sprite.animation == &"idle","reward six frames then restores idle")
	p.play_gain_anim()
	Input.action_press("dash")
	await ticks(3)
	Input.action_release("dash")
	await ticks(22)
	expect(seen.get("dash",{}).size() == 4 and p._gain_anim_timer == 0.0,"dash interrupts pickup cleanly and displays all four frames")
	await ticks(30)
	p.play_gain_anim()
	p.take_damage(1,p.position.x-60)
	var damaged_hp: int = p.get_hearts()
	expect(sprite.animation == &"hurt" and p._gain_anim_timer == 0.0,"nonfatal damage interrupts pickup immediately")
	await ticks(38)
	expect(seen.get("hurt",{}).size() == 4 and p.get_hearts() == damaged_hp,"four hurt poses with no extra damage")
	# A long level floor isolates held-run recovery from slopes, portals and a second pickup.
	p.set_physics_process(false)
	var floor_body := StaticBody2D.new()
	var floor_shape := CollisionShape2D.new()
	var slab := RectangleShape2D.new()
	slab.size = Vector2(1500,20)
	floor_shape.shape = slab
	floor_body.add_child(floor_shape)
	floor_body.position = Vector2(8100,40)
	root.add_child(floor_body)
	var clone = load("res://scenes/player/player.tscn").instantiate()
	clone.position = Vector2(8000,26)
	root.add_child(clone)
	var death_sprite: AnimatedSprite2D = clone.get_node("Visual/AnimatedSprite2D")
	await ticks(20)
	Input.action_press("move_right")
	await ticks(10)
	clone.play_gain_anim()
	await ticks(105)
	expect(death_sprite.animation == &"run" and clone.state==clone.State.RUN,"pickup resumes held run, not a stale idle")
	Input.action_release("move_right")
	await ticks(20)
	# Presentation never delays the live campaign failure/retry overlay.
	clone.take_damage(999,clone.global_position.x+50)
	expect(death_sprite.animation == &"defeat" and clone.get_hearts()==0,"fatal hit immediately selects defeat")
	var death_frames := {}
	for i in 33:
		if death_sprite.animation == &"defeat":
			death_frames[death_sprite.frame] = true
		await physics_frame
	expect(death_frames.size()==5,"fatal reaction reaches all five frames in existing damage window")
	clone.queue_free()
	floor_body.queue_free()
	game.audio.shutdown()
	game.queue_free()
	for i in 8:
		OS.delay_msec(8)
		await process_frame
	print("ORI_MOTION ", "PASS" if failures==0 else "FAIL", " checks=",checks," failures=",failures," seen=",seen)
	quit(0 if failures==0 else 1)
