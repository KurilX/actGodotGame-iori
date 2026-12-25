extends SceneTree
const Foe:=preload("res://src/bloodmoon/vespers_middle.gd")
class Dummy extends CharacterBody2D:
	var hits:=0
	func take_damage(_damage:int,_from_x:float)->void:hits+=1
var n:=0
var errors:=0
var scene:=Node2D.new()
var target:=Dummy.new()
var arena:=Rect2(0,0,480,230)
func assert_that(v:bool,s:String)->void:
	n+=1
	if not v:
		errors+=1
		printerr("FAIL ",s)
func _initialize()->void:call_deferred("run")
func sample(f:Node,skill:String)->void:

	f.global_position=f.home
	target.global_position=f.home+Vector2(57,0)
	f._begin_skill(skill)
func pt(mark:Array)->Vector2:
	var p:Vector2=mark[1]
	if mark[0]=="line":return p.lerp(mark[2],.65)
	if mark[0]=="ring":return p+Vector2.from_angle(float(mark[4])+PI)*float(mark[2])
	return p
func run()->void:
	root.add_child(scene);scene.add_child(target)
	var floor_body:=StaticBody2D.new();floor_body.collision_layer=1;floor_body.position=Vector2(240,235)
	var fs:=CollisionShape2D.new();var fr:=RectangleShape2D.new();fr.size=Vector2(480,14);fs.shape=fr;floor_body.add_child(fs);scene.add_child(floor_body)
	await physics_frame;await physics_frame
	var total:=0
	for id in Foe.MOVES:
		var f:=Foe.new();scene.add_child(f)
		f.setup(id,target,Vector2(220,228),arena);f.set_physics_process(false)
		assert_that(f.is_in_group("enemy") and f.is_in_group("hurtable") and f.collision_layer==4,id+" participates in the player attack path")
		assert_that(f.sprite.texture!=null and f.sprite.texture.get_size()==Vector2(240,256),id+" loads 12-cel 80x64 atlas in engine")
		# Preferred first move is actually contextual, not a disguised rotation.
		f.counter=0;f.last_used.clear();f.last_action="";f.guard_memory=0.
		target.global_position=f.global_position+Vector2(23,0)
		var near_pick:=f._choose_action()
		target.global_position=f.global_position+Vector2(118,-44)
		var raised_pick:=f._choose_action()
		var expect_near:Dictionary={"scribe":"palimpsest","hound":"false_retreat","reliquary":"shield_check","chorister":"broken_ring"}
		var expect_raised:Dictionary={"scribe":"crossquill","hound":"double_bound","reliquary":"open_rose","chorister":"three_notes"}
		assert_that(near_pick==expect_near[id],id+" responds to close pressure")
		assert_that(raised_pick==expect_raised[id],id+" switches tactics for a raised/laterally distant player")

		var auto_path:={}
		target.global_position=Vector2(260,228)
		for ix in 22:
			target.global_position=Vector2(230+(ix%4)*35,228-(47 if ix%3==0 else 0))
			f.stage=Foe.Beat.REST;f.rest=0.;f._physics_process(1./60.)
			auto_path[f.skill]=1
		assert_that(auto_path.size()==Foe.MOVES[id].size(),id+" all options selected by AI")
		for name:String in Foe.MOVES[id]:
			total+=1;sample(f,name)
			var pre:=target.hits
			var telegraph:Array=f._marks(true)
			var lock:=f.lock_point
			assert_that(not telegraph.is_empty(),name+" draws telegraph")
			target.global_position=Vector2(460,165)
			var t:=0.
			while t<float(Foe.TIME[name][0])-.03:
				f._physics_process(1./60.);t+=1./60.
			assert_that(f.stage==Foe.Beat.WARN and target.hits==pre,name+" no early damage")
			assert_that(f.lock_point==lock and telegraph==f._marks(true),name+" lock does not follow dodges")
			var saw_active:=false
			for j in 170:
				f._physics_process(1./60.);saw_active=saw_active or f.stage==Foe.Beat.ACTIVE
				if f.stage==Foe.Beat.RECOVER:break
			assert_that(saw_active and f.stage==Foe.Beat.RECOVER and target.hits==pre,name+" attack has a safe escape and distinct recovery")
			# On contact with the marked trajectory the actual receiver fires exactly once.
			sample(f,name)
			if name=="vigil":f.take_hit(1,f.global_position.x+10*f.face)
			f.stage=Foe.Beat.ACTIVE;f.phase_age=0.
			f.strike_connected=false
			var arrived:=false
			for j in 160:
				var marks:Array=f._marks(false)
				if not marks.is_empty():target.global_position=pt(marks[0])+Vector2(0,20)
				f._physics_process(1./60.)
				if f.stage!=Foe.Beat.ACTIVE:break
				if target.hits>pre:arrived=true
			assert_that(arrived and target.hits==pre+1,name+" unique real damage call")
			assert_that(float(Foe.TIME[name][0])>=.4 and float(Foe.TIME[name][2])>=.60,name+" fair readable windows")
		if id=="reliquary":
			f.stage=Foe.Beat.REST;f.skill="";f.face=1;var before:=f.hp
			f.take_hit(2,f.global_position.x+20);assert_that(f.hp==before,"front shield denies frontal sword")
			f.take_hit(2,f.global_position.x-20);assert_that(f.hp==before-2,"walking behind shield works")
			f.stage=Foe.Beat.RECOVER;f.take_hit(2,f.global_position.x+20)
			assert_that(f.hp==before-4,"recovery exposes shield front")
			sample(f,"vigil");f.stage=Foe.Beat.ACTIVE;f.phase_age=.4
			assert_that(f._marks(false).is_empty(),"wait out vigil without attacking")
			f.take_hit(1,f.global_position.x+f.face*12);assert_that(not f._marks(false).is_empty(),"hit vigil and it returns stored light")
			f.stage=Foe.Beat.RECOVER
		if id=="chorister":
			sample(f,"broken_ring");var ring:Array=f._marks(true)[0]
			var safe:Vector2=ring[1]+Vector2.from_angle(ring[4])*ring[2]
			assert_that(not f._contact(ring,safe),"visible ring opening is a real no-damage arc")
			sample(f,"staff_rest");f.phase_age=.35
			assert_that(not f._marks(false).any(func(m):return f._contact(m,f.lock_point)),"the space between ledger lines is safe")
		var deaths:=[0];f.died.connect(func(_foe):deaths[0]+=1)
		f.take_hit(50,f.global_position.x-f.face*10);f.take_hit(50,f.global_position.x)
		assert_that(deaths[0]==1 and f.dead and not f.is_in_group("hurtable"),id+" death signal exactly once")
	assert_that(total==14,"14 distinct behavior modules")
	print("BLOODMOON_MIDDLE: ",n-errors,"/",n,"; distinct=",total)
	quit(0 if errors==0 else 1)
