extends SceneTree
## Graphical Godot, isolated saves. Not a screenshot of the earlier design HTML.
class MemorySave extends "res://src/systems/save_system.gd":
	var value := ""
	func _storage_get() -> String: return value
	func _storage_set(text: String) -> void: value = text
	func _storage_remove() -> void: value = ""

func _initialize() -> void: run.call_deferred()

func snap(dir: String,name: String) -> bool:
	for i in 5: await process_frame
	await RenderingServer.frame_post_draw
	var img := root.get_texture().get_image()
	if img==null or img.is_empty() or img.save_png(dir.path_join(name+".png"))!=OK:
		printerr("CAPTURE FAILED ",name)
		return false
	print(name," ",img.get_size())
	return true

func run() -> void:
	var out := ProjectSettings.globalize_path("res://.godot/journal-ui")
	DirAccess.make_dir_recursive_absolute(out)
	root.min_size = Vector2i(0,0)
	root.size = Vector2i(960,540)
	var game = preload("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game)
	var save := MemorySave.new()
	game.add_child(save)
	game.save = save
	game._menu.bind_save(save)
	var ok := await snap(out,"01-journal-menu-empty")
	game._on_start_new()
	game.journal.close()
	game.trials = 1
	game._return_to_menu()
	ok = await snap(out,"02-journal-menu-saved") and ok
	game.preview = true
	game._campaign_room(0,2)
	game.journal.open("memory")
	game.journal.reel.elapsed = 1.45
	ok = await snap(out,"03-journal-dialogue") and ok
	root.size = Vector2i(680,460)
	ok = await snap(out,"04-journal-dialogue-narrow") and ok
	game.journal.close()
	game._enter_menu()
	ok = await snap(out,"05-journal-menu-narrow") and ok
	game.audio.shutdown()
	game.queue_free()
	for i in 8: await process_frame
	quit(0 if ok else 1)
