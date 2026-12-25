extends SceneTree
## Godot runtime smoke and geometry verification. Purely local; no saves / network.
const Boss = preload("res://src/crimson_chapel/mothkeeper.gd")
const Book = preload("res://src/crimson_chapel/choreography.gd")
class Target extends CharacterBody2D:
	var wounds := 0
	func take_damage(value: int, _x: float) -> void: wounds += value
var total := 0
var failed := 0
var room: Node2D
var hero: Target
var keeper
var deaths := 0
var states: Array[int] = []

func _initialize() -> void:
	call_deferred("run")

func check(x: bool, label: String) -> void:
	total += 1
	if not x: failed += 1; printerr("FAIL: ",label)

func run() -> void:
	room=Node2D.new();root.add_child(room)
	var bg:=Sprite2D.new()
	bg.centered=false;bg.texture=preload("res://src/crimson_chapel/chapel_art.gd").texture("chapel");room.add_child(bg)
	hero=Target.new();room.add_child(hero);hero.position=Vector2(110,218)
	keeper=Boss.new();room.add_child(keeper)
	keeper.setup(hero,Rect2(0,0,480,218))
	keeper.boss_died.connect(func(): deaths+=1)
	keeper.phase_changed.connect(func(p): states.append(p))
	keeper.set_physics_process(false)
	check(bg.texture!=null and bg.texture.get_size()==Vector2(480,270),"original room texture")
	check(keeper.art.texture!=null and keeper.textures.combat.get_size()==Vector2(1024,672),"original 48-frame combat texture")
	for pair in keeper.ink.textures.values(): check(pair[0]!=null and pair[1]!=null,"native color and additive stamp")
	keeper.take_hit(1000,0)
	check(keeper.hp==80 and keeper.state==Boss.State.INTRO,"entry invulnerable")
	for i in 540: keeper._physics_process(1.0/60)
	check(keeper.state==Boss.State.REST and keeper.collision_layer==4,"entry hands off to damaging gameplay")
	check(hero.wounds==0,"entry never hurts player")
	for p in [1,2]:
		for g in (5 if p==1 else 15):
			var variants: Array=[]
			for v in 2:
				keeper.start_route(g,v)
				var keys:Array=keeper.route.duplicate()
				var visited:Dictionary={}
				var sampled:Dictionary={}
				var damage_events:=0
				var limit:=0
				while keeper.state==Boss.State.CHAIN and limit<1800:
					visited[keeper.move]=true
					keeper._physics_process(1.0/60)
					sampled[keeper.frame]=true
					damage_events+=keeper.damage_shapes.size()
					limit+=1
				check(limit<1800 and visited.size()>1 and sampled.size()>2 and damage_events>0, "route p%d/g%d/%d plays/harms/recovers"%[p,g,v])
				variants.append(keys)
			check(variants[0]!=variants[1],"A/B really branch p%d/g%d"%[p,g])
		if p==1:
			keeper.rest();keeper.phase=1;keeper.start_route(0,0)
			var hp_before:int=keeper.hp
			keeper.take_hit(41,100)
			check(keeper.hp<hp_before and keeper.state==Boss.State.TRANSFORM and states==[2],"HP crossover once")
			var unchanged:int=keeper.hp
			keeper.take_hit(3,100)
			check(keeper.hp==unchanged and keeper.collision_layer==0,"transition cannot be interrupted")
			for i in 425: keeper._physics_process(1.0/60)
			check(keeper.state==Boss.State.REST and keeper.ink.used>=1 and keeper.collision_layer==4,"halo remains in combat")
	keeper.phase=2;keeper.start_route(8,0)
	keeper.move="pillarLeft";keeper.clock=.56;hero.wounds=0;hero.position=Vector2(51,218);keeper.hits.clear()
	keeper._physics_process(0.0)
	check(hero.wounds==1,"first narrow column hits occupied lane")
	keeper.hits.clear();hero.wounds=0;hero.position.x=82;keeper._physics_process(0.0)
	check(hero.wounds==0,"between columns remains safe")
	keeper.move="knifeSeq";keeper.locked.clear();keeper.clock=.18;keeper._physics_process(0.0)
	var where:Vector2=keeper.locked[0];hero.position.x+=110;keeper.clock+=.14;keeper._physics_process(0.0)
	check(keeper.locked[0]==where,"knife never homes after target lock")
	keeper.move="moonLow";keeper.choice=0;keeper.clock=.30+.08+.50;hero.wounds=0;hero.position=Vector2(478-190,218-67);keeper._physics_process(0)
	check(hero.wounds==0,"jump over low tide")
	keeper.move="draw";keeper.clock=.15;keeper._physics_process(0);check(keeper.frame==2 and keeper.blade_axis(keeper.frame).size()==2,"draw blade integrated by 0.14s")
	check(Book.AXES.size()==48 and Book.ROUTES.size()==15 and keeper.ink.slots.size()<=32,"bounded art buffers and full bank")
	keeper.take_hit(999,25);keeper.take_hit(999,25);check(deaths==1,"win exactly once")
	print("CHAPEL BOSS: ",total-failed,"/",total," passed")
	quit(1 if failed else 0)
