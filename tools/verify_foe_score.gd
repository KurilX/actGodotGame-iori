extends SceneTree
## Unit coverage for every chart edge; then use actual campaign scene callbacks,
## root audio, actual player collision/break/recovery states and stage hazards.
const Score := preload("res://src/campaign/foe_score.gd")
const Gesture := preload("res://src/campaign/foe_gesture.gd")
var n := 0
var bad := 0
var game
var routes := 0
var anchors := 0

func _initialize() -> void: run.call_deferred()

func check(ok: bool, what: String) -> void:
	n+=1
	if not ok:
		bad+=1
		print("FAIL ",what)

func exhaust(z: int) -> void:
	var probe := Score.new()
	probe.bind(z)
	var chart := probe.chart
	var signatures := {}
	for node in chart.nodes:
		var moves: Dictionary = {}
		var ids: Dictionary = {}
		var edges: Array = chart.nodes[node].edges
		check(edges.back()[0]=="*","default edge "+str(z)+node)
		for e in edges:
			check(chart.nodes.has(e[1]),"valid edge "+str(z)+node)
		for d in [24.0,89.0,155.0]:
			for air in [false,true]:
				for result in ["evaded","touched","miss"]:
					var a := probe.pick(edges,d,air,result,3)
					check(a==probe.pick(edges,d,air,result,3),"stable "+str(z)+node)
					ids[a]=true
					moves[chart.nodes[a].move]=true
		for e in edges: check(ids.has(e[1]),"reachable edge "+str(z)+node+str(e))
		if moves.size()>1: signatures[node]=true
	check(signatures.size()>=2,"multiple decision nodes "+str(z))
	for phase in [1,2,3]:
		for swap in [true,false]:
			for dist in [31.,85.,151.]:
				for air in [false,true]:
					var p := Score.new()
					p.bind(z)
					var move := p.begin(phase,3 if swap else 1,24.,dist,air)
					var seen := 0
					while move!="" and seen<8:
						seen+=1
						check(chart.nodes.has(p.cursor),"known node")
						move=p.advance(24+seen,155.0-dist if swap else dist,not air if swap else air,"evaded" if swap else "miss")
					check(seen==(2 if phase==1 else 3),"bounded route "+str(z))
					check(p.cursor=="" and p.steps==0,"stops")
					routes+=1
	var edited := Score.new()
	edited.bind(z,["扫突扫突扫",probe.chart.original_chains[1],probe.chart.original_chains[2]])
	var manual := ""
	for cycle in 3:
		var step := edited.begin(1,cycle,10.0,20.0,false)
		var size := 0
		while step!="" and size<6:
			manual+=step
			size+=1
			step=edited.advance(10.5,100.,false,"miss")
		check(size<=2,"edited score keeps punish windows")
	check(manual=="扫突扫突扫","workbench phase override preserves every authored move")
	var first := probe.begin(2,3,30,19,false)
	check(first=="绝","signature on phase change")
	probe.cancel()
	check(probe.begin(3,6,33,92,false)!="绝","signature reuse cooldown")
	probe.cancel()
	check(probe.begin(3,9,39,92,false)=="绝","signature returns after cooldown")

func assert_keys(f) -> void:
	var original: Vector2 = f.position
	var collision: Vector2 = f.get_node("CollisionShape2D").shape.size
	var size: Vector2 = f.poses[0].get_size()
	var material: ShaderMaterial = f.body.material
	check(material==f.level.lighting.creature[f.role], "authored frames use the local relief")
	check(is_equal_approx(float(material.get_shader_parameter("authored_ink")),1.0),"relief preserves hand-painted ink")
	check(not f.gesture.use_parent_material and f.gesture.material==null and f.gesture.z_index>f.body.z_index,"tell ink is clean and above costume")
	check(f.get_node("ContactPrint").body==f,"independent feet contact")
	f._start_move("rake")
	for state in ["coil","follow","recover"]:
		match state:
			"coil":
				f.timer=f.wind*0.75
			"follow":
				f._fire()
				f.timer=f.length*0.40
			"recover":
				f.beat=f.Beat.REST
				f.timer=0.64
		Gesture.pose(f)
		var expected: String="z%02d_r%d_%s.png"%[f.zone,f.role,state]
		check(f.body.texture.resource_path.ends_with(expected),"bound runtime image "+expected)
		check(f.body.texture.get_size()==size,"same animation canvas "+expected)
		check(f.body.material==material and f.gesture.material==null,"animation preserves light and readable cues "+expected)
		check(f.position==original and f.get_node("CollisionShape2D").shape.size==collision,"pose leaves collision alone "+expected)
	f.beat=f.Beat.STALK
	f.velocity=Vector2.ZERO

func run() -> void:
	game=preload("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game)
	game.preview=true
	var art_required := "--require-foe-art" in OS.get_cmdline_user_args()
	for name in ["chime","draw","rush","vault","weight","ground","weave","arc"]:
		var key: String="foe_"+name
		var snd: AudioStream = game.audio._sfx_streams.get(key)
		check(snd!=null and snd.get_length()>=0.15,"SFX loaded "+key)
		game.audio.play_sfx(key,-12)
		check(game.audio._sfx_players.any(func(v): return v.stream==snd and v.bus=="SFX"),"SFX bus "+key)
	for z in 12:
		exhaust(z)
		game._campaign_room(z,0)
		var field=game._room
		var roles := {}
		for m in field.get_children():
			if m.get_script()!=preload("res://src/campaign/foe.gd"): continue
			if roles.has(m.role): continue
			roles[m.role]=true
			m.cycle=2
			m._begin_chain()
			check(m.move==["vault","glide","brace"][m.role],"regular alternate "+str(z))
			check(m.beat==m.Beat.TELL and m.wind>=0.46,"normal tell")
			if art_required:
				check(m.motion_frames.size()==3,"all authored normal poses "+str(z)+str(m.role))
				assert_keys(m)
				m._start_move(["vault","glide","brace"][m.role])
			var frozen_aim: Vector2 = m.target
			m.player.position.x+=12
			check(m.target==frozen_aim,"locked aim")
			m._fire()
			check(m._melee() and m._area().has_area(),"regular active box")
			m.timer=0.0
			m._strike(0.0)
			check(m.beat==m.Beat.LINK and m.timer>=0.18,"regular link gap")
			m._next()
			check(m.beat==m.Beat.REST and m.timer>=0.8,"regular punish")
			anchors+=1
		check(roles.size()==3,"3 actual mobs")
		game._campaign_room(z,3)
		var st=game._room
		var boss=st.boss
		var p=st.player
		check(boss.score.chart.id==Score.charts[z].id,"actual roster chart")
		if art_required:
			check(boss.motion_frames.size()==3,"all authored boss poses "+str(z))
			assert_keys(boss)
		for grade in [st.RoomLight.OFF,st.RoomLight.SOFT,st.RoomLight.ATMOSPHERE]:
			st.lighting.set_grade(grade)
			check(boss.body.material==st.lighting.material_for(3) and boss.gesture.material==null,"light grade applies to sprite, not warning")
			check(boss.get_node("ContactPrint").body==boss,"ground shadow ownership")
		st.eye.allow_shake=false
		for key in ["rake","vault","brace","glide"]:
			p.position=boss.position+Vector2(34,0)
			p._invuln=100
			boss._start_move(key)
			var hp_before: int = p.get_hearts()
			check(boss.wind>=0.42 and hp_before==p.get_hearts(),"min tell")
			boss._fire()
			p.position=boss._area().get_center()+Vector2(0,12)
			boss._strike(0.01)
			check(boss.struck and boss.outcome=="evaded" and p.get_hearts()==hp_before,"invulnerable overlap "+key)
			var box: Rect2 = boss._area()
			var loc: Vector2 = boss.position
			Gesture.pose(boss)
			check(boss._area()==box and boss.position==loc,"visual never changes damage box")
		# Held telegraphs must both cancel on stun/phase break and wait for fire.
		boss._start_move("种")
		var mark=boss.held_marks[0]
		mark._physics_process(boss.wind+1)
		check(mark.held and not mark.struck and mark.age<mark.delay,"hitstop cannot fire early")
		boss._cancel_chain()
		check(mark.is_queued_for_deletion() and boss.held_marks.is_empty(),"cancels preview")
		boss._start_move("雨")
		var rain=boss.held_marks[0]
		boss._fire()
		check(not rain.held and is_equal_approx(rain.age,boss.wind),"arm with strike")
		boss.phase=1
		boss.hp=boss.max_hp
		boss.cycle=0
		p.position=boss.position+Vector2(35,0)
		boss._begin_chain()
		boss._fire()
		boss.timer=0
		boss._strike(0.01)
		check(boss.beat==boss.Beat.LINK and boss.timer>=0.18,"actual boss link")
		boss._next()
		check(boss.beat==boss.Beat.TELL and boss.score.steps==2,"actual boss branch")
		boss._fire()
		boss.timer=0
		boss._strike(0.01)
		boss._next()
		check(boss.beat==boss.Beat.REST and boss.timer>=0.8,"actual boss punish")
		await physics_frame
	game.audio.shutdown()
	game.queue_free()
	for i in 8:
		OS.delay_msec(10)
		await process_frame
	print("PASS" if bad==0 else "FAIL"," foe score: ",n," assertions, ",routes," deterministic graph walks, ",anchors," actual mob slots, 12 actual bosses; failures=",bad)
	quit(1 if bad else 0)
