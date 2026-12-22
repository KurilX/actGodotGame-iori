extends SceneTree
## Deterministic playtest. Does not patch stats, skip time, warp, or deal damage directly.
const Book := preload("res://src/campaign/book.gd")
var game
var failures := 0
var light_only := false

func _initialize() -> void:
	test.call_deferred()

func release() -> void:
	for key in ["dash","attack","heavy","move_right","move_left","jump"]: Input.action_release(key)

func act(key: String,down: bool) -> void:
	if down and not Input.is_action_pressed(key): Input.action_press(key)
	elif not down and Input.is_action_pressed(key): Input.action_release(key)

func test() -> void:
	game = preload("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game)
	game.preview = true
	light_only = "--hold-light" in OS.get_cmdline_user_args()
	for zone in 12:
		game.trials = (1<<zone)-1
		var attempt := 0
		var won := false
		while attempt<(1 if light_only else 3) and not won:
			release()
			game._campaign_room(zone,3)
			var room = game._room
			room.travel.disconnect(game._go)
			var boss = room.boss
			var p = room.player
			var frames := 0
			var counter := 0
			var casts := []
			var wounds := [0]
			p.damaged.connect(func(value): wounds[0]+=value)
			boss.skill_started.connect(func(key): casts.append(key))
			while frames<120*70 and not paused and not room.boss_won:
				frames += 1
				var dx: float = boss.position.x-p.position.x
				var dist := absf(dx)
				var due: bool = boss.beat==boss.Beat.TELL and boss.timer<0.082 and boss._melee() and dist<boss.reach+20
				var turn: bool = p.facing!=signf(dx)
				var avoid := due and not light_only
				act("dash",avoid and p._dash_cd<=0)
				act("move_left",dx<0 and (dist>39 or turn or avoid))
				act("move_right",dx>0 and (dist>39 or turn or avoid))
				var attack: bool = dist<55 and not avoid
				if light_only:
					act("attack",attack)
				else:
					var mix: String = ["JJJL","LJL","JJLL"][attempt]
					var can_act: bool = p.state!=p.State.HURT and (not p.is_attacking() or p._get_attack_timer()>float(p._current_seg().dur)*0.47)
					var send: bool = can_act and not p._combo_buffer and not p._heavy_buffer and attack and frames%4==0
					act("attack",send and mix[counter%mix.length()]=="J")
					act("heavy",send and mix[counter%mix.length()]=="L")
					if send: counter+=1
				await physics_frame
			won = room.boss_won
			print("%02d %s try %d  %s  %.2fs  taken=%d boss=%d  %s"%[zone+1,room.region.boss,attempt+1,"clear" if won else "defeat",frames/120.0,wounds[0],boss.hp if is_instance_valid(boss) else 0,"".join(casts)])
			Engine.time_scale = 1.0
			if paused: game.journal.close()
			attempt += 1
			release()
		if not won: failures += 1
	print("Combat clears %d/12"%(12-failures))
	game.audio.shutdown()
	game.queue_free()
	# Fixed-fps tests may outrun the audio mixing thread.
	for end_frame in 10:
		OS.delay_msec(12)
		await process_frame
	await process_frame
	quit()
