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
var licensed := false
var complete := false
func _initialize() -> void: run.call_deferred()
func ck(value: bool,note: String) -> void:
	checks+=1
	if not value:
		print("FAIL ",note)
		errors+=1

func expect_cue(cue: String) -> void:
	var a=game.audio
	var id := Score.track_for(cue)
	var path := Score.path_for(id) if licensed else Score.standard_path(cue)
	ck(a._current_zone==cue,"cue "+cue)
	if licensed and not complete:
		ck(a._music_id=="" and not a._bgm_player.playing and not a._outgoing.playing,"incomplete licensed score stays silent "+cue)
	else:
		ck(a._bgm_player.playing and (not licensed or a._music_id==id),"playing "+cue)
		ck(a._bgm_player.stream != null and a._bgm_player.stream.resource_path==path,"exact track "+cue)
		if licensed:
			ck(a._bgm_player.stream != null and a._bgm_player.stream.loop,"official loop "+cue)
		ck(a._bgm_player.bus==&"BGM","isolated BGM bus")

func run() -> void:
	var args := OS.get_cmdline_user_args()
	licensed = "--iori-licensed-music" in args or "--expect-missing" in args
	complete = licensed and not "--expect-missing" in args
	ck(Score.uses_licensed_music()==licensed,"expected build mode")
	if licensed:
		ck(Score.missing_tracks().is_empty()==complete,"expected missing/complete sources")
	game=preload("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game)
	var mem:=MemorySave.new()
	game.add_child(mem);game.save=mem;game._menu.bind_save(mem)
	await process_frame
	expect_cue("menu")
	var prev: AudioStreamPlayer=game.audio._bgm_player
	game._on_start_new()
	expect_cue("land0")
	if complete:
		ck(prev==game.audio._bgm_player,"shared title/first-area theme keeps player")
	elif not licensed:
		ck(prev!=game.audio._bgm_player,"standard title/first area keep distinct tracks")
	ck(paused and game.audio._bgm_player.can_process() and not game._room.can_process(),"intro holds room, not score")
	for z in 12:
		game._campaign_room(z,0,0,false)
		expect_cue("land"+str(z))
		game._campaign_room(z,3,0,false)
		expect_cue("duel"+str(z))
	for t in [0,4095]:
		game.trials=t
		game._go(12,0)
		if licensed:
			expect_cue("ending_home" if t==4095 else "ending_alone")
		else:
			expect_cue("duel11") # baseline plays through the journal
		ck(paused and game.journal.page=="ending","ending handoff")
		game.journal._finish_reel();game.journal.close()
		game._process(0.51)
		expect_cue("land11" if licensed else "duel11")
	game.audio.set_zone("boss")
	expect_cue("boss")
	game.audio.set_zone("courtyard")
	expect_cue("courtyard")
	for invalid in ["","land-1","duel12","land01","landx","unregistered"]:
		ck(Score.track_for(invalid)=="","reject unknown id")
	game.audio.set_zone("unregistered")
	if licensed:
		ck(not game.audio._bgm_player.playing and not game.audio._outgoing.playing,"invalid licensed cue silences both players")
	else:
		expect_cue("courtyard") # unrecognized cue leaves the standard track unchanged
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
