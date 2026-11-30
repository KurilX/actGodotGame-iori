extends SceneTree

## 音频调用链 headless 验证：
## 1. AudioMgr 创建后 BGM/SFX 总线存在
## 2. set_zone('menu') 后 BGM playing == true
## 3. play_sfx 后 SFX pool 有 player 在响
## 4. AudioServer 总线 peak（headless Dummy driver 也走信号链，peak 应 > 0）

func _init() -> void:
	call_deferred("_run")

func _run() -> void:
	var root_node := root
	var audio := Node.new()
	audio.name = "AudioMgr"
	audio.set_script(load("res://src/systems/audio_manager.gd"))
	root_node.add_child(audio)
	await root_node.get_tree().process_frame
	await root_node.get_tree().process_frame

	print("== bus 检查 ==")
	print("BGM bus idx: ", AudioServer.get_bus_index("BGM"))
	print("SFX bus idx: ", AudioServer.get_bus_index("SFX"))

	print("== set_zone('menu') ==")
	audio.set_zone("menu")
	await root_node.get_tree().process_frame
	var bgm: AudioStreamPlayer = audio.get_node("Bgm")
	print("BGM playing: ", bgm.playing, " stream: ", bgm.stream != null,
		  " bus: ", bgm.bus, " volume_db: ", bgm.volume_db)

	print("== play_sfx('swing_light') ==")
	audio.play_sfx("swing_light")
	await root_node.get_tree().process_frame
	var any_playing := false
	for c in audio.get_children():
		if c is AudioStreamPlayer and c != bgm and c.playing:
			any_playing = true
	print("SFX pool any playing: ", any_playing)

	print("== set_zone('courtyard') ==")
	audio.set_zone("courtyard")
	await root_node.get_tree().process_frame
	await root_node.get_tree().create_timer(0.2).timeout
	print("BGM playing after zone switch: ", bgm.playing,
		  " stream: ", bgm.stream != null)

	print("== AudioServer bus info ==")
	for bus_name in ["Master", "BGM", "SFX"]:
		var idx := AudioServer.get_bus_index(bus_name)
		if idx >= 0:
			print(bus_name, " idx=", idx, " send=",
				  AudioServer.get_bus_send(idx))

	print("AUDIO_CHECK_DONE")
	quit(0)
