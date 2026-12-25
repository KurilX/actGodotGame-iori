extends SceneTree
## Simulated Godot input drives the regular player attack; no direct take_hit calls.
const Catalog:=preload("res://src/bloodmoon/bestiary.gd")
const Ori:=preload("res://scenes/player/player.tscn")
var checks:=0
var failed:=0
func _initialize()->void:call_deferred("run")
func chk(b:bool,why:String)->void:
	checks+=1
	if not b:failed+=1;printerr("FAIL: ",why)
func run()->void:
	var world:=Node2D.new();root.add_child(world)
	var floor_body:=StaticBody2D.new();floor_body.position=Vector2(240,214)
	var shape:=CollisionShape2D.new();var rect:=RectangleShape2D.new();rect.size=Vector2(480,18);shape.shape=rect
	floor_body.add_child(shape);world.add_child(floor_body)
	for k:String in Catalog.ALL:
		var ori=Ori.instantiate();ori.position=Vector2(154,205);world.add_child(ori)
		var f=Catalog.create(k);world.add_child(f);f.setup(k,ori,Vector2(180,205),Rect2(0,0,480,240))
		f.set_physics_process(false)
		if k in ["moth","lodestar","gargoyle"]:f.position=Vector2(180,184)
		if k=="reliquary":f.face=1 # approach shield carrier from its exposed back
		for i in 5:await physics_frame
		var initial:int=f.hp;var tags:={}
		ori.hit_landed.connect(func(target,damage):if target==f:tags[k]=damage)
		Input.action_press("attack");await physics_frame;await physics_frame;Input.action_release("attack")
		for i in 48:await physics_frame
		chk(f.hp<initial,k+" took damage through Ori attack shape")
		chk(tags.has(k),k+" sent actual hit feedback to player")
		world.remove_child(f);f.free();world.remove_child(ori);ori.free()
		await physics_frame
	print("BLOODMOON_ORI_CONTACT 10 foes; ",checks," assertions, ",failed," failures")
	world.queue_free();await process_frame;quit(1 if failed else 0)
