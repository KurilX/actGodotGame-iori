extends RefCounted
## Music sources are exclusive per build; no remote stream or runtime fallback between modes.
const STANDARD_CLASSIC := {
	"courtyard": "res://assets/audio/bgm/bgm_courtyard.mp3",
	"boss": "res://assets/audio/bgm/bgm_boss_ambient.ogg",
	"menu": "res://assets/audio/bgm/bgm_piano_a.ogg",
}
const ROOT := "res://assets/audio/maou/maou_loop_bgm_fantasy"
const CREDIT := "音楽：魔王魂 / 森田交一 — https://maou.audio/"
const TRACKS := ["07","08","12","13","15"]
# Chapter order matches levels/thread.json. Related regions share recurring motifs.
const EXPLORATION := ["08","07","07","08","07","13","08","13","07","07","13","07"]
const BATTLE := ["12","12","15","12","12","15","12","15","12","15","15","15"]
# Playback mix only. Source files are unchanged. Target roughly -23 LUFS for fields,
# -21 LUFS during fights; the user's BGM bus setting is applied independently.
const GAIN_DB := {"07":-14.4,"08":-13.3,"12":-12.3,"13":-14.6,"15":-12.5}
static func track_for(cue: String) -> String:
	match cue:
		"menu","courtyard","ending_alone": return "08"
		"ending_home": return "13"
		"boss": return "12"
	var prefix: String = "land" if cue.begins_with("land") else "duel" if cue.begins_with("duel") else ""
	if prefix.is_empty(): return ""
	var nstr := cue.trim_prefix(prefix)
	if not nstr.is_valid_int(): return ""
	var n := nstr.to_int()
	if str(n)!=nstr or n<0 or n>=EXPLORATION.size(): return ""
	return str(EXPLORATION[n] if prefix=="land" else BATTLE[n])

static func path_for(id: String) -> String:
	return ROOT+id+".ogg" if id in TRACKS else ""

static func uses_licensed_music() -> bool:
	return OS.has_feature("maou_music") or (OS.has_feature("editor") and "--iori-licensed-music" in OS.get_cmdline_user_args())

static func missing_tracks() -> PackedStringArray:
	var missing := PackedStringArray()
	for id in TRACKS:
		if not ResourceLoader.exists(path_for(id)):
			missing.append(id)
	return missing

static func standard_path(cue: String) -> String:
	if cue == "menu":
		return "res://assets/audio/thread/title.ogg"
	if not track_for(cue).is_empty() and (cue.begins_with("land") or cue.begins_with("duel")):
		return "res://assets/audio/thread/%s.ogg" % cue
	return STANDARD_CLASSIC.get(cue, "")

static func standard_stream(cue: String) -> AudioStream:
	var path := standard_path(cue)
	if not path.is_empty() and ResourceLoader.exists(path):
		var stream := ResourceLoader.load(path) as AudioStream
		if path.begins_with("res://assets/audio/thread/") and stream is AudioStreamOggVorbis:
			stream.loop = true
		return stream
	# Match the campaign baseline's legacy title alternative in standard builds only.
	if cue == "menu" and ResourceLoader.exists(STANDARD_CLASSIC["menu"]):
		return ResourceLoader.load(STANDARD_CLASSIC["menu"]) as AudioStream
	return null
