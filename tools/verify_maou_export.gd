extends SceneTree
## Run against a finished game pack from an empty working directory.
func _initialize() -> void:
	var failed := not OS.has_feature("maou_music")
	if failed:
		printerr("Pack lacks the Maou Damashii export feature.")
	for id in ["07", "08", "12", "13", "15"]:
		var path := "res://assets/audio/maou/maou_loop_bgm_fantasy%s.ogg" % id
		if not ResourceLoader.exists(path) or not ResourceLoader.load(path) is AudioStreamOggVorbis:
			printerr("Invalid or missing licensed score resource: ", path)
			failed = true
	var legacy := [
		"res://assets/audio/bgm/bgm_courtyard.mp3", "res://assets/audio/bgm/bgm_boss_ambient.ogg",
		"res://assets/audio/bgm/bgm_piano_a.ogg", "res://assets/audio/bgm/bgm_piano_b.ogg",
		"res://assets/audio/thread/title.ogg",
	]
	for chapter in range(12):
		for prefix in ["land", "duel"]:
			legacy.append("res://assets/audio/thread/%s%d.ogg" % [prefix, chapter])
	for path in legacy:
		if ResourceLoader.exists(path):
			printerr("Unexpected legacy BGM in licensed pack: ", path)
			failed = true
	if not ResourceLoader.exists("res://assets/audio/thread/needle.wav"):
		printerr("Game pack is missing unrelated sound effects.")
		failed = true
	if not failed:
		print("PASS licensed game pack")
	quit(1 if failed else 0)
