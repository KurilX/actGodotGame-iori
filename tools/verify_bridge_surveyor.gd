extends "res://tools/verify_thread_village.gd"
## Runs the real stage menu and walking/dialogue input without the owner's save.
const Cast := preload("res://src/campaign/village_cast.gd")
const APPROVED := "e39b03782cd14cfb878031fa45f3401cdb035885269291d978f0a53f36a8b7ec"

func _initialize() -> void:
	run_surveyor.call_deferred()

func shot(id: String) -> void:
	if not "--cast-ui" in OS.get_cmdline_user_args(): return
	await RenderingServer.frame_post_draw
	var image:=root.get_texture().get_image()
	check(image != null and not image.is_empty(),"rendered frame for "+id)
	if image and not image.is_empty(): print("PNG "+id+" "+Marshalls.raw_to_base64(image.save_png_to_buffer()))

func strong_bounds(image:Image)->Rect2i:
	var lo:=image.get_size()
	var hi:=Vector2i.ZERO
	for y in image.get_height():
		for x in image.get_width():
			if image.get_pixel(x,y).a<.5:continue
			lo=Vector2i(mini(lo.x,x),mini(lo.y,y))
			hi=Vector2i(maxi(hi.x,x+1),maxi(hi.y,y+1))
	return Rect2i(lo,hi-lo)

func verify_assets() -> void:
	check(FileAccess.get_sha256(Cast.SURVEY_ATLAS)==APPROVED,"approved exact atlas bytes")
	var saved:Texture2D
	for i in 3:
		var pose:=Cast.portrait(Cast.SURVEYOR,i)
		check(pose is AtlasTexture,"each expression is an atlas region")
		if not pose is AtlasTexture: continue
		check(pose.region==Cast.SURVEY_REGIONS[i] and pose.get_size()==Vector2(374,842),"authored expression crop %d"%i)
		if saved: check(pose.atlas==saved,"all poses share one texture")
		saved=pose.atlas
		check(pose.get_image().get_used_rect()==Rect2i(0,0,374,842),"complete authored image for %d"%i)
	var base:=Cast.texture(Cast.SURVEYOR,"s0")
	for i in 4:
		var frame:=Cast.texture(Cast.SURVEYOR,"s%d"%i)
		check(frame!=null and frame.get_size()==Vector2(100,100),"actual world sprite %d"%i)
		if frame and base:
			var bounds:=strong_bounds(frame.get_image())
			check(bounds.position.y in [35,36] and bounds.end.y==99,"approved breathing range and stable sole: %d"%i)
	var original:=load("res://art/characters/ori/frames/ori_idle_0.png") as Texture2D
	if original and base:
		var ori:=strong_bounds(original.get_image())
		var actor:=strong_bounds(base.get_image())
		check(absf(float(ori.size.y)/original.get_height()-float(actor.size.y)/base.get_height())<.018,"Ori and surveyor share in-world visible height, not portrait aspect ratio")
	var font:=preload("res://src/ui/game_font.gd").get_font()
	for glyph in ["巡","桥","测","绘","岔","滑","盏"]:
		check(font.has_char(glyph.unicode_at(0)),"bundled CJK font: "+glyph)

func run_surveyor() -> void:
	verify_assets()
	root.min_size=Vector2i.ZERO
	root.size=Vector2i(960,540)
	game=preload("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game)
	var save:=MemorySave.new()
	game.add_child(save)
	game.save=save
	game._menu.bind_save(save)
	await wait(10)
	await key(KEY_ENTER)
	await key(KEY_ESCAPE)
	game.wins=1
	game.village_notes=2
	game.relics.wallet=24
	game._campaign_room(1,0)
	if game.journal.page!="":game.journal.close()
	await wait(85)
	var p=game._player
	if p.position.x<125:
		Input.action_press("move_right")
		for k in 220:
			await physics_frame
			if p.position.x>=126:break
		Input.action_release("move_right")
	await wait(11)
	check(Village.at_sign(game._room),"walked to the physical forest sign")
	if not Village.at_sign(game._room):
		print("sign fixture position ",p.position)
		quit(1)
		return
	await key(KEY_E)
	v=game.journal.village
	check(game.journal.page=="village" and v.area==1 and paused,"physical interaction enters forest")
	if not v.visible: quit(1);return
	check(v.actors.size()==4 and v.data.npcs.size()==3 and v.data.npcs[1].role=="weaver","only one added visitor; A-Qing identity and count unchanged")
	check(Village.by_zone(0).get("visitors",[]).is_empty(),"porcelain village is unaffected")
	var notes:int=v.notes
	await walk(410)
	check(v.near_actor()==-1,"not interactable outside normal radius")
	await key(KEY_E)
	check(v.mode=="walk","outside radius does not open dialogue")
	await walk(423)
	check(v.near_actor()==3 and absf(v.ground_y(v.wx)-v.ground_y(450.))<1.,"reachable from flat bridge deck")
	await shot("01-walkup")
	await key(KEY_E)
	check(v.mode=="talk" and v.speaker==3 and v.lines.size()==3 and v.expression()==0,"keyboard walk-up opens normal expression")
	await shot("02-normal")
	await key(KEY_ENTER)
	check(v.mode=="talk" and v.slide==1 and v.expression()==1,"advance uses approved happy pose")
	await shot("03-happy")
	await tap(Village.ACT.get_center())
	check(v.mode=="talk" and v.slide==2 and v.expression()==2,"touch next uses approved thinking pose")
	await shot("04-thinking")
	await key(KEY_ENTER)
	check(v.mode=="walk" and v.speaker==-1 and v.notes==notes and game.village_notes==notes,"optional talk doesn't stamp progress or trigger cutscene")
	await key(KEY_E)
	check(v.expression()==0,"revisit starts in neutral expression")
	await key(KEY_ESCAPE)
	check(v.mode=="walk" and v.notes==notes,"early leave is safe")
	await walk(345)
	await key(KEY_E)
	check(v.speaker==1 and "瓷扣" in v.lines[0],"original A-Qing cross-village exchange still selected")
	await key(KEY_ENTER)
	await key(KEY_ENTER)
	check(bool(v.notes&256) and bool(v.notes&16),"original encounter writes both original bits")
	await walk(245)
	await key(KEY_E)
	check(game.journal.page=="relic_shop","original stall still opens its own menu")
	await tap(Vector2(300,45))
	check(game.relics.wallet<24 and game.relics.owned.has("compass"),"original shop purchase debits and grants standard stock")
	await key(KEY_ESCAPE)
	check(game.journal.page=="village" and v.mode=="walk","shop back returns to the village")
	var scene=game._room
	await walk(48)
	await key(KEY_E)
	check(not paused and game._room==scene and not v.visible,"unchanged gate returns to original room")
	game.audio.shutdown()
	game.queue_free()
	await wait(5)
	print("SURVEYOR PASS ",checks-failures,"/",checks)
	quit(1 if failures else 0)
