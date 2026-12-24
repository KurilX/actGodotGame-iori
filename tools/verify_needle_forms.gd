extends SceneTree
## Input-driven integration, not a catalog-only count. Runs against the shipped Player scene.
const Moves=preload("res://src/player/needle_routes.gd")
const Actor=preload("res://scenes/player/player.tscn")
var world:Node2D
var p
var hits:=0
var bad:=0
var checks:=0
func ok(v:bool,n:String)->void:
	checks+=1
	if not v:
		bad+=1
		push_error("FORM CHECK "+n)
func ticks(n:int)->void:
	for i in n: await physics_frame
func _initialize()->void:
	run.call_deferred()
func reset(air:bool,mask:int)->void:
	for a in ["drop_down","jump","attack","heavy","dash","move_right"]: Input.action_release(a)
	if is_instance_valid(p):
		p.set_physics_process(false)
		p._hitbox.set_active(false)
		await ticks(3)
		p.free()
	p=Actor.instantiate()
	p.position=Vector2(0,-630 if air else -1)
	world.add_child(p)
	p.patterns=mask
	await ticks(4)
func tap(a:String)->void:
	Input.action_press(a)
	await ticks(2)
	Input.action_release(a)
func seq(word:String,down:bool)->void:
	if down: Input.action_press("drop_down")
	for j in word.length():
		var key:="attack" if word[j]=="L" else "heavy"
		var before:Array=p.get_chain().dump()
		var stamp:float=-1.0 if before.is_empty() else float(before[-1].t)
		await tap(key)
		for k in 110:
			await physics_frame
			var after:Array=p.get_chain().dump()
			if not after.is_empty() and float(after[-1].t)!=stamp and p._hitbox.can_strike: break
		if j==0: Input.action_release("drop_down")
func body(pos:Vector2,size:Vector2)->StaticBody2D:
	var b:=StaticBody2D.new()
	var cs:=CollisionShape2D.new()
	var r:=RectangleShape2D.new()
	r.size=size
	cs.shape=r
	b.add_child(cs)
	b.position=pos
	world.add_child(b)
	return b
func run()->void:
	world=Node2D.new()
	root.add_child(world)
	body(Vector2(0,24),Vector2(4000,48))
	var ids:={}
	var keys:={}
	var core:=0
	for r in Moves.all():
		var id:=str(r.id)
		if r.lane=="relic": continue
		core+=1
		ok(not ids.has(id) and not keys.has(str(r.lane)+str(r.word)),"distinct node "+id)
		keys[str(r.lane)+str(r.word)]=true
		ids[id]=true
		await reset(r.lane=="air",4095)
		await seq(r.word,true)
		ok(p.move_name==r.name and p.current_form.get("id","")==id,"actual input "+id+" got "+str(p.move_name))
		if p.current_form.get("id","")!=id: continue
		ok(p._anim.animation=="form_"+id and p._anim.sprite_frames.get_frame_count(p._anim.animation)==6,"six-cel clip "+id)
		ok(p._hitbox.damage==int(p._strike.dmg) and p._hitbox.can_strike,"live contact "+id)
		ok(p._anim.frame in [2,3,4] and p._anim.sprite_frames.get_frame_texture(p._anim.animation,2).get_width()==100,"contact art "+id)
		var guard:=0
		while p.state==p.State.ATTACK and guard<80:
			guard+=1
			await physics_frame
		ok(not p._hitbox.can_strike,"recover "+id)
		if int(r.gate)>0:
			ok(Moves.find_move(r.lane,r.word,(1<<(int(r.gate)-1))-1).is_empty(),"not learned early "+id)
			ok(not Moves.find_move(r.lane,r.word,(1<<int(r.gate))-1).is_empty(),"old wins migrate "+id)
	ok(core==68 and ids.size()==68,"68 distinct additions")
	await reset(false,0)
	await seq("LLL",true)
	ok(p.move_name!="截灯","locked move not executable")
	await reset(false,0)
	await tap("jump")
	await ticks(7)
	await tap("jump")
	ok(p._jump_spent and p.velocity.y<0 and p._anim.animation=="form_hop","default second jump uses its own animation")
	await ticks(4)
	var vy:float=p.velocity.y
	await tap("jump")
	ok(p.velocity.y>vy,"third jump refused")
	await ticks(140)
	ok(p.is_on_floor() and not p._jump_spent,"landing restores one use")
	await reset(true,4095)
	await seq("LL",false)
	ok(p.move_name=="飞剪","neutral aerial light can branch")
	await reset(true,4095)
	p.set_meta("iori_relic_effects",{"air_echo":true})
	Input.action_press("drop_down")
	await tap("attack")
	await ticks(9)
	await tap("heavy")
	await ticks(18)
	Input.action_release("drop_down")
	ok(p.move_name=="余响","equipped extra air skill")
	await reset(false,0)
	p.set_meta("iori_relic_effects",{"move_scale":1.25,"dash_cooldown_scale":0.75})
	Input.action_press("move_right")
	await ticks(65)
	Input.action_release("move_right")
	ok(absf(p.velocity.x-180.0)<3.0,"relic modifies actual movement")
	await tap("dash")
	ok(p._dash_cd<0.425 and p._dash_cd>0.25,"relic modifies actual dash recovery")
	await reset(false,0)
	await seq("LH",false)
	ok(p.move_name=="飞梭","legacy mixed route preserved")
	await reset(false,0)
	var dummy:=preload("res://src/world/training_dummy.gd").new()
	dummy.position=Vector2(20,0)
	world.add_child(dummy)
	await ticks(4)
	Input.action_press("drop_down")
	await tap("attack")
	Input.action_release("drop_down")
	var expected:=0
	var stop:=0.0
	var hit_cel:=-1
	for i in 48:
		await physics_frame
		if p._hitstop>0:
			stop=maxf(stop,p._hitstop)
			hit_cel=p._anim.frame
			expected=int(p._strike.dmg)
	ok(expected>0 and dummy.get_hp()==30-expected,"one physical dummy hit only")
	ok(stop>0 and hit_cel in [2,3],"hitstop and contact cel align")
	dummy.queue_free()
	await reset(false,0)
	Input.action_press("jump")
	await ticks(12)
	Input.action_release("jump")
	await ticks(2)
	await tap("jump")
	await seq("LL",true)
	ok(p.move_name=="飞剪" and not p.is_on_floor(),"two air strikes after real ground takeoff and double jump")
	await reset(false,4095)
	await seq("LL",true)
	p.take_damage(1,-15)
	ok(p._form_word.is_empty() and p.current_form.is_empty() and not p._hitbox.can_strike,"taking damage interrupts the active route and hitbox")
	await ticks(50)
	await seq("L",false)
	ok(p.current_form.is_empty(),"hurt route cannot resume from missing opener")
	await reset(true,4095)
	await seq("L",true)
	p.from_save_dict({"hearts":4})
	ok(p._form_word.is_empty() and p.current_form.is_empty() and not p._hitbox.can_strike and not p._jump_spent,"old save clears combat-only state")
	p.set_physics_process(false)
	p._hitbox.set_active(false)
	await ticks(3)
	world.queue_free()
	await ticks(3)
	print("NEEDLE_FORMS checks=",checks," failures=",bad," core=",core)
	quit(1 if bad else 0)
