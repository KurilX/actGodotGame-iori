extends "res://tools/verify_relics.gd"
## Interaction checks include real project input, both merchants and all narrator lines.
const Cast:=preload("res://src/campaign/village_cast.gd")
const Village:=preload("res://src/campaign/village.gd")
func _initialize()->void: run_cast.call_deferred()
func maybe_capture(name:String)->void:
	if not "--cast-ui" in OS.get_cmdline_user_args():return
	await RenderingServer.frame_post_draw
	var im:=root.get_texture().get_image()
	if im and not im.is_empty():print("PNG "+name+" "+Marshalls.raw_to_base64(im.save_png_to_buffer()))
func walk_village_to(v,target:float)->void:
	var right:=float(v.wx)<target
	var action:="move_right" if right else "move_left"
	Input.action_press(action)
	for i in 720:
		await physics_frame
		if (right and v.wx>=target) or (not right and v.wx<=target):break
	Input.action_release(action)
	await frames(3)
	ck(absf(v.wx-target)<3.,"actual walking reaches %s"%target)

func strong_bounds(image:Image)->Rect2i:
	var lo:=image.get_size()
	var hi:=Vector2i.ZERO
	for y in image.get_height():
		for x in image.get_width():
			if image.get_pixel(x,y).a<.5:continue
			lo=Vector2i(mini(lo.x,x),mini(lo.y,y))
			hi=Vector2i(maxi(hi.x,x+1),maxi(hi.y,y+1))
	return Rect2i(lo,hi-lo)

func run_cast()->void:
	var all_poses:={}
	var ori:=load("res://art/characters/ori/frames/ori_idle_0.png") as Texture2D
	var hero:=strong_bounds(ori.get_image())
	ck(absf(float(hero.end.y)/ori.get_height()-.987)<.005,"native Ori floor standard")
	ck(Cast.KEYS.size()==9,"all nine stable keys in cast")
	for role in Cast.KEYS:
		var idle_hashes:={}
		var runtime_frames:={}
		var saved_sheet:Texture2D
		for i in 4:
			var frame:=Cast.texture(role,"s%d"%i)
			ck(frame is AtlasTexture and frame.get_size()==Vector2(100,100),"native 100px atlas frame: %s:%d"%[role,i])
			if not frame is AtlasTexture:continue
			var img:=frame.get_image()
			var b:=strong_bounds(img)
			ck(b.end.y==99,"unchanged sole: %s:%d"%[role,i])
			ck(absf(float(hero.size.y)/ori.get_height()-float(b.size.y)/frame.get_height())<.1,"Ori scale, not portrait scale: %s:%d"%[role,i])
			ck(frame.filter_clip and (not saved_sheet or frame.atlas==saved_sheet),"one clipped street image allocation: "+role)
			saved_sheet=frame.atlas
			idle_hashes[img.get_data().hex_encode().sha256_text()]=true
		for t in 380:
			var frame:=Cast.frame(role,float(t)/100.,false)
			if frame:runtime_frames[frame]=true
		ck(idle_hashes.size()==4 and runtime_frames.size()==4,"four different drawn poses seen by the actual clock: "+role)
		for i in 3:
			var im:=Cast.portrait(role,i)
			var dims:=Vector2(374,842) if role==Cast.SURVEYOR else Cast.PORTRAIT
			ck(im is AtlasTexture and im.get_size()==dims,"three full-body dialogue regions: %s:%d"%[role,i])
			if not im is AtlasTexture:continue
			var dest:=Cast.fit(im,Rect2(2,3,106,123))
			ck(Rect2(2,3,106,123).grow(.01).encloses(dest) and absf(dest.size.aspect()-dims.aspect())<.001,"dialogue/merchant fit with no stretching: %s:%d"%[role,i])
			if role!=Cast.SURVEYOR:ck(im.atlas==saved_sheet,"dialogue reuses street texture: "+role)
			var h:=im.get_image().get_data().hex_encode().sha256_text()
			ck(not all_poses.has(h),"unique authored expression: %s:%d"%[role,i])
			all_poses[h]=true
	ck(Cast.portrait("unknown",1)==null,"malformed role is safe")
	var font:=preload("res://src/ui/game_font.gd").get_font()
	for label in ["铜枝","苔织","瓷灯村织物流商","菌桥村织物流商","补碗师","听雨师"]:
		for code in label:ck(font.has_char(code.unicode_at(0)),"packaged font: "+code)
	root.size=Vector2i(960,540)
	game=preload("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game)
	var m:=MemorySave.new()
	game.add_child(m)
	game.save=m
	game._menu.bind_save(m)
	await frames(8);await key(KEY_ENTER);await key(KEY_ESCAPE)
	game.wins=1
	game.relics.wallet=30
	for zone in 2:
		# Separate simulated customers; both stores share the real compass item ID.
		game.relics.owned.clear()
		game._campaign_room(zone,0)
		if game.journal.page!="":game.journal.close()
		await frames(120)
		var v=game.journal.village
		game.journal.open("village")
		v.enter(zone,0,game._player._anim.sprite_frames,-1,true)
		await frames(24)
		if "--cast-ui" in OS.get_cmdline_user_args():
			ck(v.street_set.studio!=null,"real meshes in a live SubViewport")
			ck(v.street_set.triangles>300 and v.street_set.triangles<24500,"bounded geometry: "+str(v.street_set.triangles))
			ck(v.street_set.studio.size==Vector2i(480,270),"single low-resolution render target")
		await walk_village_to(v,218.)
		await maybe_capture("street-%d"%zone)
		for i in 3:
			var n:Dictionary=v.data.npcs[i]
			await walk_village_to(v,float(n.x))
			await frames(24)
			await key(KEY_E)
			ck(v.speaker==i and v.mode=="talk","real input opened "+str(n.name))
			var a:int=v.expression()
			var seen:Dictionary={a:true}
			await maybe_capture("actor-%s-0"%n.role)
			await key(KEY_ENTER)
			seen[v.expression()]=true
			ck(v.expression()!=a,"first and second lines change facial pose: "+str(n.name))
			await maybe_capture("actor-%s-1"%n.role)
			await key(KEY_ENTER)
			if v.mode=="show":v.finish_show()
			await frames(22)
			await key(KEY_E)
			ck(not seen.has(v.expression()) and v.lines.size()==1,"return greeting completes three distinct expressions: "+str(n.name))
			await maybe_capture("actor-%s-2"%n.role)
			await key(KEY_ENTER)
		await walk_village_to(v,Visual.STALL_X)
		await frames(27)
		await key(KEY_E)
		ck(game.journal.page=="relic_shop" and game.journal.shop_verdict=="","native merchant UI opens at village stall")
		await maybe_capture("shop-%d-neutral"%zone)
		var shop = game.journal.Shop
		ck(shop.get_font().get_font_name().contains("Fusion Pixel") and shop.get_font().has_char("织".unicode_at(0)),"native embedded pixel font and CJK coverage")
		ck(game.journal.shop_chars<game.journal.shop_line.length(),"merchant greeting types progressively")
		await tap(shop.SPEECH.get_center())
		ck(game.journal.shop_chars==game.journal.shop_line.length(),"touch reveals full greeting")
		await tap(shop.ASK.get_center())
		ck(game.journal.shop_kind.begins_with("询问") and game.journal.shop_verdict=="","ask does not buy")
		await tap(shop.BUY.get_center())
		ck(game.journal.shop_verdict=="bought","merchant actual purchase alters expression")
		ck(game.journal.shop_mood==1 and game.journal.shop_kind.begins_with("成交"),"purchase reveals item-specific merchant dialogue")
		await tap(shop.SPEECH.get_center())
		await maybe_capture("shop-%d-bought"%zone)
		game.relics.wallet=0
		await tap(shop.row_rect(1).get_center())
		await tap(shop.BUY.get_center())
		ck(game.journal.shop_verdict=="poor" or game.journal.shop_verdict=="locked","merchant declined transaction shows concerned state")
		await maybe_capture("shop-%d-blocked"%zone)
		game.relics.wallet=32
		if zone==1:
			await tap(shop.row_rect(2).get_center())
			await tap(shop.BUY.get_center())
			ck(game.journal.shop_verdict=="locked" and game.relics.wallet==32,"locked echo cannot charge")
			game.wins=3
			await tap(shop.row_rect(1).get_center())
			await key(KEY_RIGHT)
			await key(KEY_ENTER)
			ck("mend" in game.relics.owned and game.relics.wallet==22,"keyboard selects explicit purchase")
			await tap(shop.row_rect(2).get_center())
			await pad(JOY_BUTTON_DPAD_RIGHT)
			await pad(JOY_BUTTON_A)
			ck("echo" in game.relics.owned and game.relics.wallet==6,"controller confirms explicit shop purchase")
		else:
			await tap(shop.row_rect(3).get_center())
			await tap(shop.BUY.get_center())
		ck(game.journal.shop_kind.begins_with("搭配") and game.journal.shop_mood==1,"a pair triggers its own reaction")
		await tap(shop.SPEECH.get_center())
		for line: String in game.journal.shop_lines:
			ck(not "，。！？；：、".contains(line.left(1)),"Chinese punctuation stays with preceding glyph")
		await maybe_capture("shop-%d-pair"%zone)
		await key(KEY_ESCAPE)
		ck(v.visible and absf(v.wx-Visual.STALL_X)<6.,"same merchant return origin")
		game.relics.wallet=30
		game.journal.close()
	game.audio.shutdown()
	game.queue_free()
	await frames(5)
	print("CAST QA ",checks-failures,"/",checks)
	quit(1 if failures else 0)
