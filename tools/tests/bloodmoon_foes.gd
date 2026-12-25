extends SceneTree
## Deterministic combat module probe: actual Godot physics broadphase, target
## damage function, tiles and rendered game assets; no project save access.
const Foe:=preload("res://src/bloodmoon/region_foe.gd")
const Book:=preload("res://src/bloodmoon/bestiary.gd")
class Target extends CharacterBody2D:
	var hits:=0
	func take_damage(_n:int,_x:float)->void:hits+=1
var scene:=Node2D.new()
var dummy:=Target.new()
var failed:=0
var checks:=0
func _initialize()->void:call_deferred("run")
func check(b:bool,why:String)->void:
	checks+=1
	if not b:failed+=1;printerr("FAIL: ",why)
func ground(r:Rect2)->void:
	var b:=StaticBody2D.new()
	b.position=r.get_center();b.collision_layer=1;b.collision_mask=0
	var c:=CollisionShape2D.new();var rect:=RectangleShape2D.new()
	rect.size=r.size;c.shape=rect;b.add_child(c);scene.add_child(b)
func tick(f:Node,n:int)->void:
	for j in n:f.advance(1./60.)
func run()->void:
	root.add_child(scene);scene.add_child(dummy)
	ground(Rect2(0,205,300,18));ground(Rect2(325,205,155,18))
	var c:=CollisionShape2D.new();c.name="CollisionShape2D";var box:=RectangleShape2D.new()
	box.size=Vector2(20,38);c.position=Vector2(0,-19);c.shape=box;dummy.add_child(c)
	await physics_frame;await physics_frame
	var used:Dictionary={}
	for k in Foe.INFO.keys():
		var seen:={}
		var f=Book.create(k);scene.add_child(f)
		dummy.position=Vector2(202,205)
		f.setup(k,dummy,Vector2(132,205),Rect2(0,0,480,224));f.set_physics_process(false)
		check(f.is_in_group("hurtable") and f.is_in_group("enemy") and f.collision_layer==4,"player can hit "+k)
		check(f.body.texture!=null and f.body.texture.get_width()==228,"art "+k)
		var near_guess:={"sexton":"handbell","moth":"skipper","censer":"cinder_orbit","gargoyle":"stone_drop","lodestar":"orbits","lamplighter":"lamp_retreat"}
		var far_guess:={"sexton":"toll","moth":"glass_dive","censer":"censer_pair","gargoyle":"wingcharge","lodestar":"lattice","lamplighter":"lantern_lob"}
		dummy.position=Vector2(144,205)
		check(f._choose_move()==near_guess[k],"reacts to pressure "+k)
		dummy.position=Vector2(263,205)
		check(f._choose_move()==far_guess[k],"reacts to spacing "+k)
		dummy.position=Vector2(202,205)
		for name:String in Foe.INFO[k][4]:
			f.position=f._perch();dummy.position=Vector2(202,205);f._begin(name)
			check(f.mode==Foe.Beat.TELL and f.move_id==name,"start "+name)
			check(not f.geometry(.55,true).is_empty() or not f.geometry(.8,true).is_empty(),"visible warning "+name)
			var old:Vector2=f.aim
			var marks:Array=f.geometry(.55,true).duplicate(true)
			dummy.position=Vector2(440,202)
			check(f.aim==old and marks==f.geometry(.55,true),"lock "+name)
			var before:int=dummy.hits
			tick(f,floori(float(f._timing[0])*60)-1)
			check(dummy.hits==before and f.mode==Foe.Beat.TELL,"no early damage "+name)
			for j in 110:
				if f.mode==Foe.Beat.RECOVER:break
				f.advance(1./60.)
			check(dummy.hits==before and f.mode==Foe.Beat.RECOVER,"safe exit "+name)
			var legal:bool=false
			# For every module, place the 20x38 target at a real drawn active shape,
			# not at a modelled proxy, and advance. A single cast may tick only once.
			dummy.position=Vector2(202,205);f.position=f._perch();f._begin(name);f.mode=Foe.Beat.RELEASE;f.t=0
			for j in 100:
				if f.mode!=Foe.Beat.RELEASE:break
				var u:float=clampf((f.t+1./60.)/float(f._timing[1]),0.,1.)
				f._actor_motion(u)
				var g:Array=f.geometry(u,false)
				if not g.is_empty():
					var part:Array=g[0];var pos:Vector2=part[1]
					if part[0]=="ring":pos+=Vector2(float(part[3]),0)
					if part[0]=="beam":pos=pos.lerp(part[2],.5)
					dummy.position=pos+Vector2(0,19);legal=true
				f.advance(1./60.)
			check(legal and dummy.hits==before+1,"actual hit once "+name)
			var witness := false
			# Nearby counterplay rather than an off-camera empty target: a player at
			# any of these ordinary run/jump offsets must stay unharmed for the full
			# release. Limit x travel to a fraction of the actual telegraph budget.
			var travel:=minf(74.,float(f._timing[0])*105.)
			for lift in [0.,34.,62.]:
				for offset in [0.,-travel,travel,-travel*.55,travel*.55]:
					if witness:break
					dummy.position=Vector2(202,205);f.position=f._perch();f._begin(name)
					dummy.position+=Vector2(offset,-float(lift));f.mode=Foe.Beat.RELEASE;f.t=0.
					var hit_before:=dummy.hits
					tick(f,ceili(float(f._timing[1])*60)+1)
					if dummy.hits==hit_before:witness=true
			check(witness,"nearby safe pocket "+name)
			seen[name]=true;used[name]=k
		check(seen.size()==Foe.INFO[k][4].size(),"all choices "+k)
		# AI loop (no test selection) must actually emit every move.
		var actual:={}
		f.module_started.connect(func(_k,id):actual[id]=true)
		f.position=f._perch();f.mode=Foe.Beat.ROAM;f.cooldown=0;f.cycle=0;dummy.position=Vector2(202,205)
		for j in 3200:
			f.advance(1./60.)
			if actual.size()==seen.size():break
		check(actual.size()==seen.size(),"natural AI reachability "+k)
		f.take_hit(1,33);check(f.hp==f.max_hp-1,"damage "+k)
		f.take_hit(100,33);check(f.hp==0 and f.mode==Foe.Beat.GONE and not f.is_in_group("hurtable"),"defeated "+k)
		scene.remove_child(f);f.free()
	# Sound travels over uninterrupted stone only, not the gap from 300 to 325.
	var s=Book.create("sexton");scene.add_child(s);dummy.position=Vector2(351,205)
	s.setup("sexton",dummy,Vector2(249,205),Rect2(0,0,480,230));s.set_physics_process(false)
	s._begin("toll");s.mode=Foe.Beat.RELEASE;s.t=0.;var h:=dummy.hits
	tick(s,58)
	check(dummy.hits==h and s._ground_stopped.has(0),"toll loses wave on gap")
	check(used.size()==24,"24 playable modules in this suite")
	print("BLOODMOON_BESTIARY six creatures, ",used.size()," modules, ",checks," checks, ",failed," failures")
	scene.queue_free();await process_frame;quit(1 if failed else 0)
