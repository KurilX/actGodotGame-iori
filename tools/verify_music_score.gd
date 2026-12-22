extends SceneTree
## Use the real project menu/chapters/endings but never a real player's save.
const Score := preload("res://src/systems/music_score.gd")
class MemorySave extends "res://src/systems/save_system.gd":
	var value := ""
	func _storage_get() -> String: return value
	func _storage_set(s: String) -> void: value=s
	func _storage_remove() -> void: value=""

var checks:=0
var errors:=0
var game
func _initialize() -> void: run.call_deferred()
func ck(value: bool,note: String) -> void:
	checks+=1
	if not value:
		print("FAIL ",note)
		errors+=1

func expect_cue(cue: String) -> void:
	var id := Score.track_for(cue)
	var path := Score.path_for(id)
	var a=game.audio
	ck(a._current_zone==cue,"cue "+cue)
	if ResourceLoader.exists(path):
		ck(a._music_id==id and a._bgm_player.playing,"playing "+cue)
		ck(a._bgm_player.stream.resource_path==path and a._bgm_player.stream.loop,"official loop "+cue)
		ck(a._bgm_player.bus==&"BGM","isolated BGM bus")
	else:
		ck(a._music_id=="" and not a._bgm_player.playing and not a._outgoing.playing,"missing = silence "+cue)

func run() -> void:
	game=preload("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game)
	var mem:=MemorySave.new()
	game.add_child(mem);game.save=mem;game._menu.bind_save(mem)
	await process_frame
	expect_cue("menu")
	var prev: AudioStreamPlayer=game.audio._bgm_player
	game._on_start_new()
	expect_cue("land0")
	ck(prev==game.audio._bgm_player,"shared title/first-area theme keeps player")
	ck(paused and game.audio._bgm_player.can_process() and not game._room.can_process(),"intro holds room, not score")
	for z in 12:
		game._campaign_room(z,0,0,false)
		expect_cue("land"+str(z))
		game._campaign_room(z,3,0,false)
		expect_cue("duel"+str(z))
	for t in [0,4095]:
		game.trials=t
		game._go(12,0)
		expect_cue("ending_home" if t==4095 else "ending_alone")
		ck(paused and game.journal.page=="ending","ending handoff")
		game.journal._finish_reel();game.journal.close()
		game._process(0.51)
		expect_cue("land11")
	game.audio.set_zone("boss")
	expect_cue("boss")
	game.audio.set_zone("courtyard")
	expect_cue("courtyard")
	for invalid in ["","land-1","duel12","land01","landx","unregistered"]:
		ck(Score.track_for(invalid)=="","reject unknown id")
	game.audio.set_zone("unregistered")
	ck(not game.audio._bgm_player.playing and not game.audio._outgoing.playing,"invalid zone silences both players")
	game.audio.play_sfx("swing_light")
	var any_sfx:=false
	for voice in game.audio._sfx_players:
		if voice.playing and voice.bus==&"SFX": any_sfx=true
	ck(any_sfx,"SFX works independently of score")
	game.audio.shutdown()
	game.queue_free()
	await process_frame
	print("PASS music score: " if errors==0 else "FAIL music score: ",checks," checks, ",errors," failures")
	quit(0 if errors==0 else 1)
