"""AudioManager：BGM 分场景切换 + SFX 播放。

## 设计

单例 Node（bootstrap 加入 root），两个子节点：
  · BgmPlayer   AudioStreamPlayer，bus=BGM，场景切换时 crossfade
  · SfxPool     8 个 AudioStreamPlayer 池（同一 SFX 连发不互相打断），bus=SFX

## BGM：魔王魂官方循环版，仅在游戏内播放；详见 docs/MUSIC-SCORE.md。
## SFX 与 BGM 独立，缺少曲库不会影响音效。
"""

extends Node

const SFX := {
    "foe_armor_tell": "res://assets/audio/heavy_armor/boss_tell.wav",
    "foe_armor_land": "res://assets/audio/heavy_armor/boss_land.wav",
    "silk_step": "res://assets/audio/sfx/sfx_parry.wav",
    "foe_chime": "res://assets/audio/thread/foe_chime.wav",
    "foe_draw": "res://assets/audio/thread/foe_draw.wav",
    "foe_rush": "res://assets/audio/thread/foe_rush.wav",
    "foe_vault": "res://assets/audio/thread/foe_vault.wav",
    "foe_weight": "res://assets/audio/thread/foe_weight.wav",
    "foe_ground": "res://assets/audio/thread/foe_ground.wav",
    "foe_weave": "res://assets/audio/thread/foe_weave.wav",
    "foe_arc": "res://assets/audio/thread/foe_arc.wav",
    "needle": "res://assets/audio/heavy_armor/hit_light.wav",
    "hammer": "res://assets/audio/heavy_armor/hit_heavy.wav",
    "fracture": "res://assets/audio/thread/hit_unravel.wav",
    "foot": "res://assets/audio/thread/foot.wav",
    "swing_light": "res://assets/audio/heavy_armor/swing_light.wav",
    "swing_heavy": "res://assets/audio/heavy_armor/swing_heavy.wav",
    "dash": "res://assets/audio/thread/silk_dash.wav",
    "hurt_player": "res://assets/audio/heavy_armor/hurt_player.wav",
    "enemy_hurt": "res://assets/audio/sfx/sfx_enemy_hurt.wav",
    "enemy_die": "res://assets/audio/sfx/sfx_enemy_die.wav",
    "pickup": "res://assets/audio/sfx/sfx_pickup.wav",
    "parry": "res://assets/audio/heavy_armor/parry.wav",
}

const Score := preload("res://src/systems/music_score.gd")
const FADE := 1.2        # BGM 交叉淡入淡出秒数
const SFX_POOL := 8

var _bgm_player: AudioStreamPlayer
var _sfx_players: Array[AudioStreamPlayer] = []
var _sfx_streams := {}
var _music_id := ""
var _story_music := false
var _licensed_music := false
var _licensed_ready := false
var _current_zone := ""
var _fade_tween: Tween
var _outgoing: AudioStreamPlayer


func _ready() -> void:
	# 音频总线：BGM/SFX 必须真实存在才能赋给 player.bus。
	# 项目没有 default_bus_layout.tres，直接在运行时创建——
	# 不存在的 bus 会报 "Invalid bus index -1" 且音效整条哑掉（实测）。
	if AudioServer.get_bus_index("BGM") == -1:
		var idx := AudioServer.bus_count
		AudioServer.add_bus(idx)
		AudioServer.set_bus_name(idx, "BGM")
		AudioServer.set_bus_send(idx, "Master")
	if AudioServer.get_bus_index("SFX") == -1:
		var idx2 := AudioServer.bus_count
		AudioServer.add_bus(idx2)
		AudioServer.set_bus_name(idx2, "SFX")
		AudioServer.set_bus_send(idx2, "Master")

	_bgm_player = AudioStreamPlayer.new()
	_bgm_player.name = "Bgm"
	_bgm_player.bus = "BGM"
	add_child(_bgm_player)
	_outgoing = AudioStreamPlayer.new()
	_outgoing.bus = "BGM"
	add_child(_outgoing)

	for i in SFX_POOL:
		var p := AudioStreamPlayer.new()
		p.bus = "SFX"
		add_child(p)
		_sfx_players.append(p)

	for key in SFX:
		var ok := ResourceLoader.exists(SFX[key])
		print("audio: sfx ", key, " exists=", ok)
		if ok:
			_sfx_streams[key] = load(SFX[key])
	_licensed_music = Score.uses_licensed_music()
	if _licensed_music:
		var missing := Score.missing_tracks()
		_licensed_ready = missing.is_empty()
		if _licensed_ready:
			print("audio: licensed score | ", Score.CREDIT)
		else:
			push_warning("Licensed BGM disabled (missing/unimported: %s). See docs/MUSIC-SCORE.md." % ", ".join(missing))
	print("audio: sfx loaded=", _sfx_streams.size())


func play_sfx(key: String, volume_db: float = 0.0) -> void:
	# Leave enough headroom for a simultaneous slash, impact and enemy sound.
	volume_db += float({"pickup":-12,"parry":-9,"hurt_player":-10,"enemy_die":-13,"fracture":-4,"hammer":-2,"needle":-2}.get(key,-1))
	if not _sfx_streams.has(key):
		return
	# 找一个空闲播放器（最久没在响的也行，简化为第一个 !playing）
	for p in _sfx_players:
		if not p.playing:
			p.pitch_scale = randf_range(0.965,1.045) if key in ["needle","hammer","foot","swing_light"] else 1.0
			p.stream = _sfx_streams[key]
			p.volume_db = volume_db
			p.play()
			return
	# Low-priority monster voices must not steal a parry or hurt cue in a crowd.
	if key.begins_with("foe_"): return
	# 池满：抢占第一个
	_sfx_players[0].pitch_scale = 1.0
	_sfx_players[0].stream = _sfx_streams[key]
	_sfx_players[0].volume_db = volume_db
	_sfx_players[0].play()


func set_zone(zone: String) -> void:
	if zone == _current_zone:
		return
	var stream: AudioStream
	var id := ""
	var start_db := -38.0
	var outgoing_db := -44.0
	var gain_db := -7.0
	if _licensed_music:
		id = Score.track_for(zone)
		# Adjacent rooms that share a leitmotif continue at the same bar.
		if id != "" and id == _music_id:
			_current_zone = zone
			return
		if _licensed_ready and id != "":
			var loop := ResourceLoader.load(Score.path_for(id)) as AudioStreamOggVorbis
			if loop != null:
				loop.loop = true
				stream = loop
				gain_db = float(Score.GAIN_DB[id])
				start_db = -58.0
				outgoing_db = -58.0
			else:
				_licensed_ready = false
				push_warning("Unreadable licensed BGM; no legacy fallback. See docs/MUSIC-SCORE.md.")
		if stream == null:
			# No remote request, stale previous music, or standard fallback.
			stop_bgm()
			_current_zone = zone
			return
	else:
		# Compatibility release: select the campaign's original score, not a missing-file fallback.
		stream = Score.standard_stream(zone)
		if stream == null:
			return
	_current_zone = zone
	_music_id = id
	if _fade_tween and _fade_tween.is_valid():
		_fade_tween.kill()
	var spare := _outgoing
	_outgoing = _bgm_player
	_bgm_player = spare
	_bgm_player.stop()
	_bgm_player.stream = stream
	_bgm_player.volume_db = start_db
	_bgm_player.play()
	_fade_tween = create_tween().set_parallel()
	_fade_tween.set_pause_mode(Tween.TWEEN_PAUSE_PROCESS if _story_music else Tween.TWEEN_PAUSE_BOUND)
	_fade_tween.tween_property(_outgoing,"volume_db",outgoing_db,FADE)
	_fade_tween.tween_property(_bgm_player,"volume_db",gain_db,FADE).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	_fade_tween.chain().tween_callback(_outgoing.stop)

func is_ending_music() -> bool:
	return _current_zone.begins_with("ending_")

func set_story_playback(on: bool) -> void:
	_story_music = on
	# Only the music follows the storyboard. Gameplay SFX stay paused with the room.
	var mode := Node.PROCESS_MODE_ALWAYS if on else Node.PROCESS_MODE_INHERIT
	_bgm_player.process_mode = mode
	_outgoing.process_mode = mode
	if _fade_tween and _fade_tween.is_valid():
		_fade_tween.set_pause_mode(Tween.TWEEN_PAUSE_PROCESS if on else Tween.TWEEN_PAUSE_BOUND)

func stop_bgm() -> void:
	_music_id = ""
	_current_zone = ""
	if _fade_tween: _fade_tween.kill()
	_bgm_player.stop()
	_outgoing.stop()


func shutdown() -> void:
	stop_bgm()
	for p in _sfx_players:
		p.stop()
		p.stream = null
	_bgm_player.stream = null
	_outgoing.stream = null
