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
func run_cast()->void:
	var all_hashes:={}
	for role in Cast.KEYS:
		var masks:={}
		for i in 3:
			var im:=Cast.portrait(role,i)
			ck(im!=null and im.get_size()==Vector2(124,144),"portrait dimensions: %s:%d"%[role,i])
			if im:
				var h:=str(im.get_image().get_data().hex_encode()).sha256_text()
				ck(not all_hashes.has(h),"unique authored expression: %s:%d"%[role,i])
				all_hashes[h]=true
		for i in 4:
			var tex:=Cast.texture(role,"s%d"%i)
			ck(tex!=null and tex.get_size()==Vector2(100,100),"same pixel canvas for idle/blink: %s:%d"%[role,i])
			if tex:masks[str(tex.get_image().get_data().hex_encode()).sha256_text()]=true
		ck(masks.size()>=3,"at least three motion states: "+role)
	ck(Cast.portrait("unknown",1)==null,"malformed role is safe")
	var font:=preload("res://src/ui/game_font.gd").get_font()
	for label in ["铜枝","苔织","瓷灯村织物流商","菌桥村织物流商"]:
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
		for i in 3:
			var n:Dictionary=v.data.npcs[i]
			v.wx=n.x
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
		v.wx=Visual.STALL_X
		await frames(27)
		await key(KEY_E)
		ck(game.journal.page=="relic_shop" and game.journal.shop_verdict=="","native merchant UI opens at village stall")
		await maybe_capture("shop-%d-neutral"%zone)
		await tap(Vector2(300,45))
		ck(game.journal.shop_verdict=="bought","merchant actual purchase alters expression")
		await maybe_capture("shop-%d-bought"%zone)
		game.relics.wallet=0
		await tap(Vector2(300,69))
		ck(game.journal.shop_verdict=="poor" or game.journal.shop_verdict=="locked","merchant declined transaction shows concerned state")
		await maybe_capture("shop-%d-blocked"%zone)
		await key(KEY_ESCAPE)
		ck(v.visible and absf(v.wx-Visual.STALL_X)<6.,"same merchant return origin")
		game.relics.wallet=30
		game.journal.close()
	game.audio.shutdown()
	game.queue_free()
	await frames(5)
	print("CAST QA ",checks-failures,"/",checks)
	quit(1 if failures else 0)
