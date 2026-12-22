"""AudioManager：BGM 分场景切换 + SFX 播放。

## 设计

单例 Node（bootstrap 加入 root），两个子节点：
  · BgmPlayer   AudioStreamPlayer，bus=BGM，场景切换时 crossfade
  · SfxPool     8 个 AudioStreamPlayer 池（同一 SFX 连发不互相打断），bus=SFX

## 场景 → BGM 映射

  教程庭院（x < 1560）  → bgm_courtyard
  BOSS 房（x >= 1560）  → bgm_boss_ambient
  菜单                  → bgm_piano_a

## 用法

  AudioMgr.play_sfx("swing_light")
  AudioMgr.set_zone("boss")     # / "courtyard" / "menu"
"""

extends Node

const SFX := {
    "needle": "res://assets/audio/thread/hit_stitch.wav",
    "hammer": "res://assets/audio/thread/hit_weft.wav",
    "fracture": "res://assets/audio/thread/hit_unravel.wav",
    "foot": "res://assets/audio/thread/foot.wav",
    "swing_light": "res://assets/audio/thread/silk_light.wav",
    "swing_heavy": "res://assets/audio/thread/silk_heavy.wav",
    "dash": "res://assets/audio/thread/silk_dash.wav",
    "hurt_player": "res://assets/audio/sfx/sfx_hurt_player.wav",
    "enemy_hurt": "res://assets/audio/sfx/sfx_enemy_hurt.wav",
    "enemy_die": "res://assets/audio/sfx/sfx_enemy_die.wav",
    "pickup": "res://assets/audio/sfx/sfx_pickup.wav",
    "parry": "res://assets/audio/sfx/sfx_parry.wav",
}

const BGM := {
    "courtyard": "res://assets/audio/bgm/bgm_courtyard.mp3",
    "boss": "res://assets/audio/bgm/bgm_boss_ambient.ogg",
    "menu": "res://assets/audio/bgm/bgm_piano_a.ogg",
}

const FADE := 1.2        # BGM 交叉淡入淡出秒数
const SFX_POOL := 8

var _bgm_player: AudioStreamPlayer
var _sfx_players: Array[AudioStreamPlayer] = []
var _sfx_streams := {}
var _bgm_streams := {}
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
	for key in BGM:
		var ok2 := ResourceLoader.exists(BGM[key])
		print("audio: bgm ", key, " exists=", ok2)
		if ok2:
			_bgm_streams[key] = load(BGM[key])
	print("audio: sfx loaded=", _sfx_streams.size(),
		  " bgm loaded=", _bgm_streams.size())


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
	# 池满：抢占第一个
	_sfx_players[0].pitch_scale = 1.0
	_sfx_players[0].stream = _sfx_streams[key]
	_sfx_players[0].volume_db = volume_db
	_sfx_players[0].play()


func set_zone(zone: String) -> void:
	if zone == _current_zone:
		return
	var stream: AudioStream = _bgm_streams.get(zone)
	if zone == "menu" or zone.begins_with("land") or zone.begins_with("duel"):
		var path := "res://assets/audio/thread/%s.ogg" % ("title" if zone == "menu" else zone)
		if ResourceLoader.exists(path):
			stream = load(path)
			stream.loop = true
	if stream == null:
		return
	_current_zone = zone
	if _fade_tween and _fade_tween.is_valid():
		_fade_tween.kill()
	var spare := _outgoing
	_outgoing = _bgm_player
	_bgm_player = spare
	_bgm_player.stop()
	_bgm_player.stream = stream
	_bgm_player.volume_db = -38.0
	_bgm_player.play()
	_fade_tween = create_tween().set_parallel()
	_fade_tween.tween_property(_outgoing, "volume_db", -44.0, FADE)
	_fade_tween.tween_property(_bgm_player, "volume_db", -7.0, FADE).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	_fade_tween.chain().tween_callback(_outgoing.stop)

func set_story_playback(on: bool) -> void:
	# Only the music follows the storyboard. Gameplay SFX stay paused with the room.
	var mode := Node.PROCESS_MODE_ALWAYS if on else Node.PROCESS_MODE_INHERIT
	_bgm_player.process_mode = mode
	_outgoing.process_mode = mode
	if _fade_tween and _fade_tween.is_valid():
		_fade_tween.set_pause_mode(Tween.TWEEN_PAUSE_PROCESS if on else Tween.TWEEN_PAUSE_BOUND)

func stop_bgm() -> void:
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
