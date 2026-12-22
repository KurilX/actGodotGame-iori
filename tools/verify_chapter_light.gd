extends SceneTree
## Rendering contract & real 2D physics support probes. Does not use player saves.
const Print:=preload("res://src/campaign/contact_print.gd")
const Stage:=preload("res://src/campaign/stage.gd")
var bad:=0
var count:=0
func check(value: bool,label: String) -> void:
	count+=1
	if not value:
		bad+=1
		printerr("FAIL ",label)
func _initialize() -> void: test.call_deferred()
func ticks() -> void:
	for i in 4:await physics_frame
func test() -> void:
	var game=preload("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game)
	game.preview=true
	check(game._menu.visible,"initial menu")
	game._menu.start_new_game.emit()
	var s=game._room
	check(s is Stage,"main menu starts campaign")
	if game.journal.page!="":game.journal.close()
	check(s.lighting.pass_rect.z_index==-3 and s.feedback.z_index>0,"scenery below cues")
	var anim=s.player.get_node("Visual/AnimatedSprite2D")
	check(anim.material==s.lighting.actor,"protagonist painted")
	check(s.player.get_node("ContactPrint").body==s.player,"player print bound")
	check(not s.player.get_node("Shadow").visible,"no duplicate classic print")
	var before=anim.modulate
	check(s.lighting.grade==Stage.RoomLight.ATMOSPHERE,"atmosphere default")
	check(s.lighting.scenery.get_shader_parameter("atmosphere"),"scenery bloom branch")
	game.journal.open("route")
	game.journal._select("light")
	check(not s.lighting.pass_rect.visible and anim.material==null,"off bypasses all shader reads")
	check(s.eye.allow_shake==game.shake_on,"shake setting independent")
	game.journal.close()
	var late=s._spawn(0,4)
	check(late.body.material==null,"off late spawn")
	game.journal._select("light")
	check(s.lighting.pass_rect.visible and late.body.material==s.lighting.actor,"soft late spawn")
	check(s.lighting.grade==Stage.RoomLight.SOFT and not s.lighting.scenery.get_shader_parameter("atmosphere"),"soft is original one-tap pass")
	check(anim.modulate==before,"gameplay tint untouched")
	game.journal._select("light")
	check(late.body.material==s.lighting.creature[0],"same spawned creature switches to ceramic")
	check(late.body.material.get_shader_parameter("family")==0,"porcelain surface classifier")
	game._campaign_room(2,3)
	s=game._room
	check(s.lighting.grade==Stage.RoomLight.ATMOSPHERE,"choice follows room")
	check(s.boss.body.material==s.lighting.creature[3],"boss receives independent engraving")
	check(s.boss.body.material.get_shader_parameter("family")==1,"copper surface classifier")
	game._campaign_room(9,3)
	s=game._room
	check(s.boss.body.material.get_shader_parameter("family")==2,"crystal surface classifier")
	check(s.lighting.material_for(55)==s.lighting.actor,"unknown role falls back to actor grade")
	var seen := {}
	for z in 12:
		game._campaign_room(z,0)
		s=game._room
		check(s.lighting.walls.size()>0 and s.lighting.far_bands.size()==2,"three depth planes %d"%z)
		check(s.player.get_node("Visual/AnimatedSprite2D").material==s.lighting.actor,"zone %d"%z)
		for role in 4:
			var m: ShaderMaterial=s.lighting.material_for(role)
			var f: int=m.get_shader_parameter("family")
			seen[f]=true
			check(m!=s.lighting.actor and f>=0 and f<=4,"room %d / shell %d"%[z+1,role])
	check(seen.size()==5,"five distinctive materials across chapters")
	game.audio.shutdown()
	game.queue_free()
	await ticks()

	var host:=Node2D.new()
	root.add_child(host)
	var floor_body:=StaticBody2D.new()
	floor_body.position=Vector2(72,94)
	var floor_shape:=CollisionShape2D.new()
	var rect:=RectangleShape2D.new()
	rect.size=Vector2(70,8)
	floor_shape.shape=rect
	floor_shape.one_way_collision=true
	floor_body.add_child(floor_shape)
	host.add_child(floor_body)
	var body:=CharacterBody2D.new()
	body.collision_layer=2
	body.position=Vector2(70,90)
	host.add_child(body)
	var shadow:=Print.new()
	shadow.setup(body,12,Color("#223344"))
	body.add_child(shadow)
	await ticks()
	check(shadow.visible and absf(shadow.global_position.y-90)<1,"standing on one-way")
	var grounded:=shadow.strength
	body.position=Vector2(71,57)
	await ticks()
	check(shadow.visible and shadow.strength<grounded and shadow.span<12 and shadow.global_position.y==90,"jump stays on surface and fades")
	body.position=Vector2(105,88)
	await ticks()
	check(shadow.visible and shadow.bounds.y<=2,"edge clips to deck")
	body.position=Vector2(116,90)
	await ticks()
	check(not shadow.visible,"no floor below shaft")
	body.position=Vector2(75,95)
	await ticks()
	check(not shadow.visible,"no projecting upward through deck")
	body.position=Vector2(70,15)
	await ticks()
	check(not shadow.visible,"no remote floor")
	body.position=Vector2(70,89)
	floor_body.collision_layer=0
	await ticks()
	check(not shadow.visible,"retracted deck makes no print")
	host.queue_free()
	await ticks()
	for i in 8:
		OS.delay_msec(10)
		await process_frame
	print("PASS chapter lighting: " if bad==0 else "FAIL chapter lighting: ",count," checks, ",bad," errors")
	quit(1 if bad else 0)
