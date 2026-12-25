extends SceneTree
## Exercise the real campaign/journal and real region bodies, not a mock port graph.
## Set an isolated APPDATA for fixture saves; --bloodmoon-pictures additionally
## emits native Viewport PNGs to stdout for CI that prohibits writing user://.
const Routes:=preload("res://src/bloodmoon/region_book.gd")
const RM:=preload("res://src/bloodmoon/rite_machine.gd")
const App:=preload("res://scenes/bootstrap.tscn")
var game:Node
var checks:=0
var failures:=0
var picture:=false
var covered:={}
func check(ok:bool,name_:String)->void:
	checks+=1
	if not ok:failures+=1;printerr("BLOODMOON_FAIL ",name_)
func _initialize()->void:call_deferred("run")
func step(n:=5)->void:
	for i in n:await physics_frame
func put(p:Vector2)->void:
	game._player.global_position=p-Vector2(0,1);game._player.velocity=Vector2.ZERO
	await step(7)
func key(k:int)->void:
	for down in [true,false]:
		var e:=InputEventKey.new();e.keycode=k;e.physical_keycode=k;e.pressed=down
		Input.parse_input_event(e);Input.flush_buffered_events();await process_frame
func snap(name_:String)->void:
	if not picture:return
	await process_frame;await RenderingServer.frame_post_draw
	var im:=root.get_texture().get_image()
	print("BLOODMOON_PNG ",name_," ",Marshalls.raw_to_base64(im.save_png_to_buffer()))
func portal(to:int)->bool:
	for d in game.moon.doors:
		if d.to==to:
			await put(d.p);game.moon.lock=0
			if not game.moon.near(d.p):printerr("BLOODMOON_WALK_BAD: ",game.moon.area," -> ",to," at ",game._player.position," wanted ",d.p)
			await key(KEY_E);await step(3)
			return not is_instance_valid(game.moon) if to==-1 else game.moon.area==to
	return false
func altar()->void:
	await put(game.moon.altar);game.moon.lock=0;await key(KEY_E);await step(2)
func run()->void:
	picture="--bloodmoon-pictures" in OS.get_cmdline_user_args()
	# Caller must use a disposable profile. Never write into a real player save.
	if not OS.get_environment("APPDATA").contains("test-profile"):
		printerr("Refusing to run without separate test-profile");quit(2);return
	game=App.instantiate();root.add_child(game);await step(2)
	if "--bloodmoon-read-fixture" in OS.get_cmdline_user_args():
		check(game.save.has_save(),"fresh process loaded native save from disk")
		game._on_continue();await step(6)
		check(is_instance_valid(game.moon) and game.moon.area==14,"cold start re-enters exact checkpoint")
		check(game.moon_state.won and game.moon_state.bell and game.moon_state.sluice and game.moon_state.shortcut and game.moon_state.seen==65535,"cold start preserves all region progression")
		print("BLOODMOON COLD READ: ",checks-failures,"/",checks);game.queue_free();await process_frame;quit(1 if failures>0 else 0);return
	game._on_start_new();await step(5)
	if game.journal.page!="":game.journal.close()
	check(game.journal.stage==game._room and game.moon_gate!=null,"real campaign entry spawned")
	await put(game.moon_gate.global_position)
	check(game.at_moon_gate(),"entry reachable and interactable grounded")
	if not game.at_moon_gate():
		printerr("BLOODMOON ENTRY ",game.moon_gate.global_position," got ",game._player.position);quit(1);return
	await key(KEY_E);await step(4)
	if not is_instance_valid(game.moon):
		printerr("BLOODMOON FAIL no entry from journal");quit(1);return
	check(game.moon.area==0 and not game._room.is_inside_tree(),"journal E enters real region; old world suspended")
	check(Routes.NAMES.size()==16 and Routes.spawns(15).is_empty(),"15 exploration + 1 exclusive boss")
	var adj:={0:true};var pending:Array=[0];var monster_kinds:={}
	while not pending.is_empty():
		var i:int=pending.pop_front()
		for d in Routes.doors(i):
			if d.to<0:continue
			var reverse:=false
			for r in Routes.doors(d.to):
				if r.to==i:reverse=true
			check(reverse,"reciprocal door %s -> %s"%[i,d.to])
			if not adj.has(d.to):adj[d.to]=true;pending.append(d.to)
		for m in Routes.spawns(i):monster_kinds[m[0]]=true
	check(adj.size()==16 and Routes.edges().size()>16,"connected cyclic topology")
	check(monster_kinds.size()==10,"10 non-boss types actually placed")
	var seen:Dictionary=game.moon_state.duplicate(true)
	check(not Routes.gate_open("seals",seen) and not Routes.gate_open("shortcut",seen),"fresh save locks front and return shortcut")
	# Upper pilgrimage route, then the lower loop. Topography still requires the player
	# body to stand on the *real* authored ledge beside every interactive portal.
	for dest in [1,6,2]:
		check(await portal(dest),"normal upper route -> "+str(dest))
	if game.moon.area!=2:quit(1);return
	check(game.moon.machine.kind=="lift" and RM.lift_at(0).y-RM.lift_at(3).y>100,"moving belfry collision")
	await snap("belfry");await altar();check(game.moon_state.bell,"ringing bell changes persistent gate")
	for dest in [10,12,4]:check(await portal(dest),"upper loop -> "+str(dest))
	if game.moon.area!=4:quit(1);return
	await snap("vestry");check(game.moon_state.shortcut and game.moon_state.checkpoint==4,"physical checkpoint + return bridge")
	for dest in [13,14]:check(await portal(dest),"front route -> "+str(dest))
	check(not await portal(15) and game.moon.area==14,"only one seal blocks boss")
	for dest in [13,4,11,3]:check(await portal(dest),"descend via lower loop -> "+str(dest))
	if game.moon.area!=3:quit(1);return
	check(game.moon.machine.kind=="tide" and RM.tide_height(1.5)==0 and RM.tide_height(3)>25,"water telegraph then damaging height")
	await altar();check(game.moon_state.sluice,"sluice solved")
	await snap("cistern")
	for dest in [8,1,5,9,7,11,4,0]:check(await portal(dest),"return circuit -> "+str(dest))
	check(await portal(-1),"return to live original campaign scene")
	check(game.journal.visible and game._room.is_inside_tree() and not game.moon_state.active and game.moon_state.bell and game.moon_state.sluice,"retains both seals and original campaign")
	await put(game.moon_gate.global_position);await key(KEY_E);await step(4)
	for dest in [4,13,14]:check(await portal(dest),"unlocked quick access -> "+str(dest))
	if game.moon.area!=14:quit(1);return
	await altar()
	# Death forces an actual rebuild, not a heal of a stale DEAD controller.
	game._player.take_damage(90,0)
	await step(140)
	check(game.moon.area==14 and game._player.get_hearts()>0,"death retries at last reached checkpoint")
	check(await portal(15),"two seals open standalone boss room")
	if game.moon.area!=15:quit(1);return
	check(is_instance_valid(game.moon.boss),"authored boss instanced")
	var boss=game.moon.boss
	boss.set_physics_process(false)
	boss.take_hit(1000,0);check(boss.hp==80,"intro cannot be hit")
	for i in 540:boss._physics_process(1./60.)
	boss.take_hit(42,0)
	for i in 425:boss._physics_process(1./60.)
	check(boss.phase==2 and boss.ink.used>0,"in-room transformation and halo")
	await snap("boss")
	var coin_before:int=game.relics.wallet
	boss.take_hit(999,10)
	check(game.relics.wallet==mini(game.relics.CURRENCY_MAX,coin_before+12),"one economic reward enters the campaign wallet")
	var paid:int=game.relics.wallet
	game.moon._won();check(game.relics.wallet==paid,"boss reward cannot be farmed by duplicate signals")
	check(game.moon_state.won,"boss death saves and opens exit")
	check(await portal(14),"exit after actual boss death signal")
	await key(KEY_M);await process_frame
	check(game.moon.hud.opened and paused,"real map overlay pauses combat")
	await snap("route")
	await key(KEY_M);await step(2)
	if "--bloodmoon-write-fixture" in OS.get_cmdline_user_args():
		print("BLOODMOON_SAVE_FIXTURE ",JSON.stringify(game.save.get_data()))
	# Real save and continue pipeline; do not depend on absolute position snapshots.
	game._return_to_menu();await step(3)
	game._on_continue();await step(5)
	check(is_instance_valid(game.moon) and game.moon.area==14 and game.moon_state.won and game.moon_state.seen==65535,"menu/continue -> checkpoint with all 16 visits")
	if is_instance_valid(game.moon):game.moon_state.won=true
	# Exercise every data-defined incoming and outgoing jamb on its real physics floor.
	# Starting room of each case is placed deterministically; traversal itself is E.
	var ndoors:=0
	for i in 16:
		for door in Routes.doors(i):
			if door.to<0:continue
			if i==15 and door.p.x>100:continue
			game._open_moon(i,Vector2(74,225),true);await step(4)
			var ok:=await portal(door.to);check(ok,"each playable door %s -> %s"%[i,door.to]);ndoors+=1
	check(ndoors>=36,"all multi-exit routes exercised")
	game._enter_menu();await step(3);game.queue_free();await process_frame;await process_frame
	print("BLOODMOON REGION: ",checks-failures,"/",checks," checks; ",ndoors," directed transitions, ",Routes.edges().size()," links, ",monster_kinds.size()," placed enemy kinds")
	quit(1 if failures>0 else 0)