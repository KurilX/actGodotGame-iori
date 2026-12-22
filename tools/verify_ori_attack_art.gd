extends SceneTree
## Godot 4.7.2. Start the actual boot scene, hold bound actions, inspect its actual
## SpriteFrames, and compare imported textures with their source PNGs. No save writes.
var fails: Array[String] = []
var visits := {}
var contact := {}
var checked := 0
var probes := {}

class HitProbe extends Area2D:
	var hits := 0
	var damage := 0
	func take_hit(amount: int, _from_x: float) -> void:
		hits += 1
		damage += amount
		set_deferred("position",Vector2(4000,4000))
func _init() -> void:
	run.call_deferred()
func expect(ok: bool, note: String) -> void:
	checked+=1
	if not ok:
		fails.append(note)
		printerr("FAIL: ",note)
func locate(n: Node):
	if n is CharacterBody2D and n.has_method("start_heavy_attack"):return n
	for child in n.get_children():
		var v=locate(child)
		if v:return v
	return null
func verify_textures(s: SpriteFrames) -> void:
	var idle := FileAccess.get_file_as_bytes("res://art/characters/ori/frames/ori_idle_0.png")
	for heavy in [false,true]:
		var stages := 3 if heavy else 4
		for j in stages:
			var name := ("heavy" if heavy else "atk")+str(j+1)
			var count := 8 if heavy else 6
			expect(s.get_frame_count(name)==count,name+" length")
			for f in count:
				var path := "res://art/characters/ori/frames/ori_"+name+"_"+str(f)+".png"
				var tx:=s.get_frame_texture(name,f)
				expect(tx!=null and tx.resource_path==path and tx.get_size()==Vector2(300,300),name+"/"+str(f)+" binding")
				var raw:=FileAccess.get_file_as_bytes(path)
				if f==0 or f==count-1:expect(raw==idle,name+" idle endpoint "+str(f))
				var im:=Image.new();expect(im.load_png_from_buffer(raw)==OK,"source decode")
				var bounds:=im.get_used_rect()
				expect(bounds.end.y==296 and bounds.position.x>0 and bounds.end.x<300,name+" ground and margin")
				# Renderer readback works with a real rendering device, but may be null on Dummy.
				var gpu:=tx.get_image()
				if gpu!=null and not gpu.is_empty():
					im.convert(Image.FORMAT_RGBA8);gpu.convert(Image.FORMAT_RGBA8)
					var same:=true
					for y in range(0,300,3):
						for x in range(0,300,3):
							var c:=im.get_pixel(x,y);var g:=gpu.get_pixel(x,y)
							if absf(c.a-g.a)>.005 or (c.a>.99 and not c.is_equal_approx(g)):
								same=false;break
						if not same:break
					expect(same,name+" renderer pixels match source")
func spawn_probe(at: Vector2) -> HitProbe:
	var probe := HitProbe.new()
	probe.add_to_group("hurtable")
	probe.collision_layer = 1 << 3 # same layer as the in-game dummy
	probe.collision_mask = 0
	probe.monitoring = false
	probe.global_position = at
	var shape := CollisionShape2D.new()
	var box := RectangleShape2D.new()
	box.size = Vector2(3, 3)
	shape.shape = box
	probe.add_child(shape)
	root.add_child(probe)
	return probe
func run() -> void:
	var boot: PackedScene=load(ProjectSettings.get_setting("application/run/main_scene"))
	expect(boot!=null,"project main scene")
	if not boot:quit(1);return
	root.add_child(boot.instantiate())
	for i in 160:await physics_frame
	var p=locate(root)
	expect(p!=null,"main scene actually spawned Ori (-- --autoplay)")
	if not p:quit(1);return
	var a: AnimatedSprite2D=p.get_node("Visual/AnimatedSprite2D")
	verify_textures(a.sprite_frames)
	expect(a.scale.is_equal_approx(Vector2(80.0 / 300.0, 80.0 / 300.0)),"80px source-cell scale retained at 300px")
	for enemy in get_nodes_in_group("enemy"):
		enemy.set_physics_process(false)
		enemy.global_position = Vector2(4000,4000)
	var hitbox: Area2D = p.get_node("AttackHitbox")
	var reach: CollisionShape2D = hitbox.get_node("CollisionShape2D")
	# Do not move the world or fake the attack state. Drive the same bound input
	# as the player; collect one instance of every move and actual hitbox overlap.
	for heavy in [false,true]:
		var action="heavy" if heavy else "attack"
		var count=3 if heavy else 4
		Input.action_press(action)
		for step in 720:
			await physics_frame
			var n=String(a.animation)
			if p.is_attacking() and n.begins_with("heavy" if heavy else "atk"):
				visits[n]=true
				var seg: Dictionary = p._current_seg()
				var clock: float = p._get_attack_timer()
				if a.frame==(4 if heavy else 3) and clock>=float(seg.hit_on) and clock<=float(seg.hit_off) and hitbox.active and not reach.disabled:
					contact[n]=true
					if not probes.has(n):
						probes[n]=[spawn_probe(reach.global_position),int(seg.dmg)]
			var all_contact:=true
			for k in count:
				var key := ("heavy" if heavy else "atk")+str(k+1)
				if not contact.has(key) or probes[key][0].hits==0:all_contact=false
			if all_contact:break
		Input.action_release(action)
		for k in count:
			var n=("heavy" if heavy else "atk")+str(k+1)
			expect(visits.has(n),n+" via input")
			expect(contact.has(n),n+" impact visually active inside damage window")
			expect(probes.has(n) and probes[n][0].hits==1 and probes[n][0].damage==probes[n][1],n+" collision delivered the unchanged damage exactly once")
			if probes.has(n):probes[n][0].queue_free()
		for i in 200:await physics_frame
		expect(String(a.animation)=="idle",action+" returns to idle")
	print("ORI_ATTACK_ART checks=",checked," failures=",fails.size()," actions=",visits.keys()," contact=",contact.keys()," collision probes=",probes.size())
	quit(1 if fails.size() else 0)
