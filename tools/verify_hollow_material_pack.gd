extends SceneTree
## Smoke the export itself, not unpacked source files. Run this external test script
## with --main-pack <exported Web preset .pck>, using the same Godot version.
func _initialize() -> void: run.call_deferred()
func run() -> void:
	var src: Texture2D=load("res://art/thread/hollow_materials.png")
	if src==null or src.get_size()!=Vector2(384,576):
		push_error("material atlas missing/incorrect in pack"); quit(1); return
	var scene: PackedScene=load("res://scenes/bootstrap.tscn")
	if scene==null:
		push_error("packed game entrypoint missing"); quit(1); return
	var game=scene.instantiate()
	root.add_child(game)
	game.preview=true
	for z in 12:
		game._campaign_room(z,0)
		var s=game._room
		for i in 14:await physics_frame
		var backed:=0
		var surfaced:=0
		for child in s.get_children():
			var script: Script=child.get_script()
			if script==null:continue
			if script.resource_path.get_file().begins_with("atlas_backwork."):backed+=1
			if script.resource_path.get_file().begins_with("stone."):surfaced+=1
		if not s.player.is_on_floor() or backed<2 or backed!=surfaced:
			push_error("room layers or live player incorrect in chapter %d (ground=%s, wall=%d, surface=%d)"%[z+1,s.player.is_on_floor(),backed,surfaced]); quit(1); return
	game.audio.shutdown();game.queue_free()
	for i in 10:
		OS.delay_msec(10)
		await process_frame
	print("PASS exported Web pack: real bootstrap / atlas / populated material chunks / grounded player in all 12 chapters")
	quit(0)
