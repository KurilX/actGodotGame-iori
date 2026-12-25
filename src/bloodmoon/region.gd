extends Node2D
## Optional side chapter. This is a physics world, not a fullscreen illustration.
const Routes:=preload("res://src/bloodmoon/region_book.gd")
const Machine:=preload("res://src/bloodmoon/rite_machine.gd")
const PLAYER:=preload("res://scenes/player/player.tscn")
const Eye:=preload("res://src/campaign/eye.gd")
const Ink:=preload("res://src/world/needle_feedback.gd")
const HUD:=preload("res://src/bloodmoon/region_hud.gd")
signal travel(dest:int, arrival:Vector2)
signal persist
signal save_quit
signal boss_victory
var area:=0
var state:Dictionary={}
var spawn:=Vector2(72,225)
var audio:Node
var player:CharacterBody2D
var eye:Camera2D
var boss:Node2D
var machine:Node2D
var hud:Control
var width:=0
var floor_y:=228.
var clock:=0.
var lock:=0.28
var busy:=false
var dead_age:=0.
var tip:=""
var tip_left:=0.
var doors:Array=[]
var altar:=Vector2.INF
var blockers:Array=[]

func _ready()->void:
	width=Routes.WIDTH[area]
	floor_y=218. if area==15 else 228.
	texture_filter=CanvasItem.TEXTURE_FILTER_NEAREST
	doors=Routes.doors(area)
	state.seen |= 1<<area
	var surfaces:=Routes.platforms(area)
	var decor=load("res://src/bloodmoon/region_set.gd").new()
	decor.room_id=area;decor.bounds=Rect2(0,0,width,270);decor.platforms=surfaces
	add_child(decor)
	for r:Rect2 in surfaces: _solid(r,r.size.y<20.)
	_solid(Rect2(-24,-64,24,380),false);_solid(Rect2(width,-64,24,380),false)
	player=PLAYER.instantiate()
	player.habitat=0;player.position=spawn;player.z_index=9;add_child(player)
	eye=Eye.new();eye.limit_left=0;eye.limit_top=0;eye.limit_right=width;eye.limit_bottom=270
	eye.position=Vector2(0,-63);player.add_child(eye);eye.make_current();eye.reset_smoothing()
	var feedback:=Ink.new();add_child(feedback);feedback.bind(player,eye,audio)
	player.stitch_step.connect(func(at:Vector2):
		var bridge:=preload("res://src/campaign/bridge.gd").new();bridge.position=at;add_child(bridge))
	player.pulse.connect(func(at:Vector2,r:float,dmg:int):
		for e in get_tree().get_nodes_in_group("hurtable"):
			if is_instance_valid(e) and e is Node2D and e.has_method("take_hit") and is_ancestor_of(e) and e.global_position.distance_to(at)<r:e.take_hit(dmg,at.x))
	for s in Routes.spawns(area):
		var foe=load("res://src/bloodmoon/bestiary.gd").create(s[0])
		add_child(foe);foe.setup(s[0],player,Vector2(s[1],s[2]),Rect2(20,10,width-40,218))
	if area in [2,3,8,11,13]:
		machine=Machine.new();machine.kind="lift" if area in [2,13] else "tide";machine.player=player;if_configure_machine();add_child(machine)
	altar=Routes.ALTARS.get(area,Vector2.INF)
	if area in [4,14]:
		state.checkpoint=area;state.shortcut=true
	if area==15 and not state.won:
		if ResourceLoader.exists(Routes.BOSS_SCRIPT):
			boss=load(Routes.BOSS_SCRIPT).new();add_child(boss)
			boss.boss_died.connect(_won)
			boss.setup(player,Rect2(0,0,width,floor_y),true)
		else: note("首领资源未安装 · 可从左侧原路离开",6)
	var layer:=CanvasLayer.new();layer.layer=83;add_child(layer)
	hud=HUD.new();hud.stage=self;layer.add_child(hud)
	persist.emit()

func if_configure_machine()->void:
	if area==13:machine.position=Vector2(25,-19)
	if area==8:machine.position=Vector2(78,26)
	if area==11:machine.position=Vector2(50,26)

func _solid(rect:Rect2,one:bool)->void:
	var body:=StaticBody2D.new();body.position=rect.get_center()
	var shape:=RectangleShape2D.new();shape.size=rect.size
	var coll:=CollisionShape2D.new();coll.shape=shape;coll.one_way_collision=one;body.add_child(coll)
	add_child(body)

func _won()->void:
	if state.won:return
	state.won=true;player.heal(99)
	note("绯蝶守廊人落败 · 礼拜堂两扇门已开启",5.0)
	boss_victory.emit();persist.emit()

func note(s:String,t:=2.)->void:
	tip=s;tip_left=t

func near(p:Vector2,dist:=29.)->bool:
	return absf(player.position.x-p.x)<dist and absf(player.position.y-p.y)<19. and player.is_on_floor()

func closest_action()->Dictionary:
	if not is_instance_valid(player):return {}
	if altar.is_finite() and near(altar):
		return {"op":"altar","text":("敲响倒钟" if not state.bell else "查看钟印") if area==2 else ("转动闸轮" if not state.sluice else "查看潮印") if area==3 else "在守夜灯前休整"}
	for d in doors:
		if near(d.p):
			return {"op":"door","text":"返回第一章" if d.to==-1 else "前往"+str(Routes.NAMES[d.to]),"door":d}
	return {}

func interact()->bool:
	if busy or lock>0. or not is_instance_valid(player) or player.get_hearts()<=0:return false
	var a:=closest_action()
	if a.is_empty():return false
	lock=.27
	if a.op=="altar":
		if area==2:
			state.bell=true;note("第一重封印已解 · 倒钟的余音传向祭衣间")
		elif area==3:
			state.sluice=true;note("第二重封印已解 · 闸轮固定，血潮退去")
			if machine:machine.raised=true
		else:
			state.checkpoint=area;player.heal(99);note("已记录守夜灯 · 体力恢复")
		persist.emit();return true
	var door:Dictionary=a.door
	if not Routes.gate_open(door.gate,state) and not (door.gate=="victory" and not is_instance_valid(boss)):
		note("另一侧的祭衣间可放下吊桥" if door.gate=="shortcut" else "还缺"+("钟印 " if not state.bell else "")+("潮印" if not state.sluice else "")+" · 上层倒钟楼，下层蓄水池" if door.gate=="seals" else "礼拜堂已封门 · 击败守廊人后开启");return true
	busy=true;travel.emit(door.to,door.arrival);return true

func _physics_process(dt:float)->void:
	clock+=dt;lock=maxf(0,lock-dt);tip_left=maxf(0,tip_left-dt)
	if not busy and (player.get_hearts()<=0 or player.position.y>345):
		dead_age+=dt
		if dead_age>=.85:
			busy=true;travel.emit(-2,Vector2.ZERO)
	if is_instance_valid(hud):hud.queue_redraw()
	if is_instance_valid(machine) and area==3:machine.raised=bool(state.sluice)
	queue_redraw()

func _draw()->void:
	# Always-visible jambs use an amber sill for open exits, maroon chains when sealed.
	for d in doors:
		var p:Vector2=d.p
		var open:=Routes.gate_open(d.gate,state)
		var c:=Color("d2a975") if open else Color("916078")
		draw_rect(Rect2(p.x-14,p.y-46,28,46),Color("14131ddd"))
		for s in [-1,1]:
			draw_rect(Rect2(p.x+s*15-2,p.y-42,4,42),Color("52506a"))
			draw_line(p+Vector2(s*15,-42),p+Vector2(0,-53),c,2)
			draw_rect(Rect2(p.x+s*14-3,p.y-23,6,3),c)
		draw_rect(Rect2(p.x-16,p.y-2,32,2),c)
		if not open:
			draw_line(p+Vector2(-13,-32),p+Vector2(13,-10),c,2)
			draw_line(p+Vector2(13,-32),p+Vector2(-13,-10),c,2)
	if altar.is_finite():
		var p:=altar
		draw_rect(Rect2(p.x-11,p.y-9,22,9),Color("564757"))
		draw_rect(Rect2(p.x-8,p.y-12,16,3),Color("d8af83"))
		draw_line(p+Vector2(0,-11),p+Vector2(0,-32),Color("967a6a"),3)
		if area==2:
			draw_arc(p+Vector2(0,-35),7,PI,TAU,10,Color("e5c990"),3)
			draw_line(p+Vector2(-8,-35),p+Vector2(8,-35),Color("dec388"),3)
		elif area==3:
			draw_arc(p+Vector2(0,-32),9,0.,TAU,12,Color("d4b092"),2)
			for i in 4:draw_line(p+Vector2(0,-32),p+Vector2(0,-32)+Vector2.from_angle(i*PI*.5)*9,Color("d4b092"),2)
		else:
			draw_rect(Rect2(p.x-5,p.y-40,10,11),Color("eba277"))
			draw_rect(Rect2(p.x-1,p.y-39,3,8),Color("ffdeb0"))