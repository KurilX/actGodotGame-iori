extends SceneTree
## Runs against the actual boot scene, not synthetic render mocks. Works headless
## for CI; under Compatibility with a display also exercises the 3D render tier.
const Stage := preload("res://src/campaign/stage.gd")
var total:=0
var bad:=0
func check(ok: bool,note: String) -> void:
	total+=1
	if not ok:
		bad+=1; printerr("FAIL HD2D ",note)
func _initialize() -> void: test.call_deferred()

func test() -> void:
	var real_draw:=DisplayServer.get_name()!="headless"
	var g=preload("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(g)
	g.preview=true
	for z in 12:
		for r in 4:
			g._campaign_room(z,r)
			var s=g._room
			var d=s.diorama
			check(s is Stage and d.stage==s,"real stage binding")
			check(d.z_index==-5 and s.lighting.pass_rect.z_index==-3 and s.player.z_index>0,"world/HUD ordering")
			check(d.points.size()>=2 and d.points.size()<=5 and d.points.size()==d.bays.size(),"bounded sites")
			check(d.baked is Texture2D and d.baked.get_size()==Vector2(256,256),"baked chapter landmark")
			check(d.current_plate!=null and d.visible and d.is_processing(),"default visible")
			if real_draw:
				check(d.camera is Camera3D and d.studio.size==Vector2i(224,168),"live 3D target")
			check(d.find_children("*","CollisionObject2D",true,false).is_empty(),"no added collision")
			var p: Vector2=s.player.position
			var exits:=int(s.exits.size())
			s.lighting.set_grade(1)
			check(d.studio==null and d.current_plate==d.baked and d.visible,"soft no 3D")
			s.lighting.set_grade(0)
			check(not d.visible and not d.is_processing() and d.studio==null,"off releases work")
			s.lighting.set_grade(2)
			check(s.player.position==p and s.exits.size()==exits,"quality leaves doors/player alone")
			if real_draw:
				s.eye.allow_shake=false
				d._process(.12)
				var before:=int(d.redraws)
				for i in 5:d._process(.12)
				check(d.angle_slot==0 and d.redraws==before,"steady reduced motion")
			await process_frame
		var glb=load("res://art/hd2d/landmarks/zone_%02d.glb"%(z+1))
		check(glb is PackedScene,"mesh import")
		if glb:
			var obj=glb.instantiate()
			check(obj is MeshInstance3D or not obj.find_children("*","MeshInstance3D",true,false).is_empty(),"real chapter mesh")
			check(obj.find_children("*","CollisionObject3D",true,false).is_empty(),"no gameplay 3D physics")
			obj.free()
	for z in 2:
		g._campaign_room(z,0)
		g.journal.visit(z)
		if z==1 and not g.journal.village.visible:
			g.wins|=1
			g.journal.visit(z)
		check(g.journal.village.visible and g.journal.village.landmark is Texture2D,"village far bank")
		g.journal.close()
	g.audio.shutdown();g.queue_free()
	for i in 8:await process_frame
	print("HD2D contract: ",total," checks, ",bad," errors; real renderer=",real_draw)
	quit(1 if bad else 0)

