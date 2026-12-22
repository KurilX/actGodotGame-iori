extends SceneTree
## Runs actual campaign and mixer rather than checking only filenames.
const GAME := preload("res://scenes/bootstrap.tscn")
const A := "res://assets/audio/heavy_armor/"
var checks := 0
var errors := 0

func _initialize() -> void:
	run.call_deferred()

func check(ok: bool, label: String) -> void:
	checks += 1
	if not ok:
		errors += 1
		printerr("FAIL: "+label)

func audible(game, file: String) -> bool:
	for voice in game.audio._sfx_players:
		if voice.playing and voice.stream and voice.stream.resource_path == A+file+".wav":
			return true
	return false

func hush(game) -> void:
	for voice in game.audio._sfx_players:
		voice.stop()

func run() -> void:
	var game = GAME.instantiate()
	game.preview = true
	root.add_child(game)
	await process_frame
	for asset in ["swing_light","swing_heavy","hit_light","hit_heavy","parry","hurt_player","boss_tell","boss_land"]:
		var cue := load(A+asset+".wav") as AudioStreamWAV
		check(cue != null and cue.get_length()>0.07 and cue.get_length()<1.5, asset+" loads as a short cue")
	game._campaign_room(0,3)
	await physics_frame
	var stage = game._room
	var foe = stage.boss
	check(is_instance_valid(foe),"actual chapter one boss loads")
	if is_instance_valid(foe):
		foe.set_physics_process(false)
		hush(game)
		foe._start_move("震")
		check(audible(game,"boss_tell") and not audible(game,"boss_land"),"boss telegraph does not preplay impact")
		foe._fire()
		check(audible(game,"boss_land"),"boss strike plays heavy impact")
		hush(game)
		foe._start_move("扫")
		foe._fire()
		check(not audible(game,"boss_tell") and not audible(game,"boss_land"),"ordinary boss slash keeps its cue")
	hush(game)
	stage.player.parried.emit(null)
	check(audible(game,"parry"),"campaign parry signal uses new cue")
	hush(game)
	var pos_before = stage.player.get_hearts()
	stage.player.take_damage(1,stage.player.position.x-10)
	check(stage.player.get_hearts()<pos_before and audible(game,"hurt_player"),"actual damage uses new player cue")
	game.audio.shutdown()
	game.queue_free()
	await process_frame
	print("ARMOR_SFX_CHECKS ", checks," failures=",errors)
	quit(1 if errors else 0)
