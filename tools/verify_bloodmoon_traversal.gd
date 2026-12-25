extends SceneTree
## Isolated native-input traversal: no teleport to ledges, no double jump or dash.
## Start the second case at its authored west doorway to isolate traversal from fighting.
const App:=preload("res://scenes/bootstrap.tscn")
var app:Node
var failures:=0
var checks:=0
func _initialize()->void:call_deferred("run")
func test(v:bool,label:String)->void:
	checks+=1
	if not v:failures+=1;printerr("WALK FAIL: ",label," @",app._player.position)
func frames(n:int)->void:
	for i in n:await physics_frame
func hold(a:String,on:bool)->void:
	if on:Input.action_press(a)
	else:Input.action_release(a)
func to_x(x:float,n:int=650)->void:
	var p=app._player
	var dir:=1 if x>p.position.x else -1
	var k:="move_right" if dir==1 else "move_left"
	hold(k,true)
	for i in n:
		if (x-p.position.x)*dir<=1.3:break
		await physics_frame
	hold(k,false);await frames(3)
func jump_right(x:float)->void:
	hold("jump",true);await to_x(x,90);hold("jump",false);await frames(52)
func run()->void:
	if not OS.get_environment("APPDATA").contains("test-profile"):quit(2);return
	app=App.instantiate();root.add_child(app);await frames(2)
	app._on_start_new();await frames(5)
	if app.journal.page!="":app.journal.close()
	var right:float=app.moon_gate.position.x
	await to_x(right,650);await frames(6)
	test(app.at_moon_gate(),"new campaign -> entrance by walking only")
	if app.at_moon_gate():app.enter_moon()
	await frames(8)
	test(is_instance_valid(app.moon) and app.moon.area==0,"real entry from walking")
	if not is_instance_valid(app.moon):app.queue_free();await process_frame;quit(1);return
	app._open_moon(2,Vector2(52,225),false);await frames(8)
	for e in app.moon.get_children():
		if e.has_method("take_hit") and e!=app._player:e.set_physics_process(false)
	await to_x(364);await frames(10)
	test(absf(app._player.position.x-364.)<10,"walk to foot of lift")
	for i in 920:
		if fposmod(app.moon.machine.clock,6.)<0.18:break
		await physics_frame
	hold("jump",true);await frames(80);hold("jump",false)
	test(app._player.is_on_floor() and app._player.position.y<220.,"jump onto lower dock")
	for i in 750:
		if app._player.position.y<117. and app._player.is_on_floor():break
		await physics_frame
	test(app._player.position.y<118. and app._player.is_on_floor(),"actual moving collision carries player up")
	await jump_right(446.)
	test(app._player.is_on_floor() and absf(app._player.position.y-115.)<3.,"jump from moving lift to gallery")
	await jump_right(512.);await to_x(541.)
	test(app.moon.near(app.moon.altar),"ordinary jump reaches belfry altar")
	test(app.moon.interact() and app.moon_state.bell,"bell seal awarded after actual climb")
	# A submerged route really damages the native player; reaching high cover prevents the next tide.
	app._open_moon(3,Vector2(103,225),true);await frames(12)
	for e in app.moon.get_children():
		if e.has_method("take_hit") and e!=app._player:e.set_physics_process(false)
	await to_x(188.)
	var initial:int=app._player.get_hearts()
	for i in 420:
		if app._player.get_hearts()<initial:break
		await physics_frame
	test(app._player.get_hearts()==initial-1,"first rising tide contacts real player exactly once")
	await frames(28)
	test(app._player.get_hearts()==initial-1,"same tide does not repeatedly damage")
	hold("jump",true);await frames(95);hold("jump",false);await frames(10)
	test(app._player.is_on_floor() and absf(app._player.position.y-198.)<3.,"jump from flood floor to safe high shelf")
	var after:int=app._player.get_hearts()
	await frames(710)
	test(app._player.get_hearts()==after,"high shelf stays dry through next cycle")
	app._enter_menu();await frames(5);app.queue_free();await process_frame;await process_frame
	print("BLOODMOON LOCOMOTION ",checks-failures,"/",checks)
	quit(1 if failures else 0)
