extends RefCounted
## Track identities are local game assets, never remote streams or generated fallbacks.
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
