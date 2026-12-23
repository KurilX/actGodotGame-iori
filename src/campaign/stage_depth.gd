extends Node
## A single render-only 3D set behind the 2D actors. Interaction is never
## projected/captured into the viewport: only the authored floor edge spans z=0.
const MeshBuild:=preload("res://src/campaign/depth_mesh.gd")
const SKIN:=preload("res://shaders/room_depth.gdshader")
const RES:=Vector2i(480,270)
const PRINT:=preload("res://shaders/chamber_print.gdshader")
const FOG:=preload("res://shaders/stage_ray.gdshader")
const BACK_NEAR:=-100.0
const BACK_FAR:=-215.0
const EYE_Z:=266.0
const FAMILIES:=[0,3,1,0,2,1,3,2,1,2,2,0]
const ART:={
	0:["324964","62788b","a5d3df","1b2947"], # old blue shadow, pearl facing, moon-blue air
	2:["24292f","424249","c88c60","161a24"], # forged steel, warm/cool oxidation, hot rivets
	9:["2a2444","393650","857cc8","15192e"], # dark violet stone, lilac fractures
	10:["272941","4f5272","b5ac83","16182f"]
}
var stage: Node2D
var enabled:=false
var studio: SubViewport
var rig: Node3D
var home: CanvasLayer
var plate: TextureRect
var eye: Camera3D
var mat: ShaderMaterial
var materials: Array[ShaderMaterial]=[]
var sources: Array[Vector2]=[]
var current_source:=Vector2(INF,INF)
var shutter_candidates: Array[Rect2]=[]
# World aperture and depth for weather caught in actual window lights.
var weather_windows:Array[AABB]=[]
var last_center:=Vector2(INF,INF)
var backdrop_anchor:=Vector2(INF,INF)
var render_count:=0
var module_count:=0
var max_triangles:=0
var side_variation:=0
var load_model:=true

func setup(host: Node2D) -> void:
	stage=host
	name="StageDepth"
	process_priority=40

func apply_grade(grade: int) -> void:
	var on:=grade==2 and DisplayServer.get_name()!="headless"
	if "--flat-stage" in OS.get_cmdline_user_args():on=false
	if on==enabled:return
	enabled=on
	if enabled:
		_start()
	else:
		_free_rig()
	if stage.lighting:
		stage.lighting.spatial_stage=enabled
		stage.lighting.scenery.set_shader_parameter("spatial_stage",enabled)
		stage.lighting.scenery.set_shader_parameter("atmosphere",grade==2 and not enabled)
		stage.lighting.pass_rect.visible=grade>0 and not enabled
		for shader in stage.lighting.source_tints:
			shader.set_shader_parameter("spatial_stage",enabled)
	set_process(enabled)

func _start() -> void:
	current_source=Vector2(INF,INF)
	stage.lighting.room_key=current_source
	last_center=Vector2(INF,INF)
	backdrop_anchor=Vector2(INF,INF)
	stage.lighting.shadow_field.clear()
	sources.clear()
	shutter_candidates.clear()
	weather_windows.clear()
	materials.clear()
	module_count=0
	side_variation=0
	max_triangles=0
	studio=SubViewport.new()
	studio.name="ChamberRender"
	studio.size=RES
	studio.own_world_3d=true
	studio.transparent_bg=true
	studio.render_target_update_mode=SubViewport.UPDATE_DISABLED
	studio.positional_shadow_atlas_size=0
	studio.msaa_3d=Viewport.MSAA_DISABLED
	studio.gui_disable_input=true
	studio.physics_object_picking=false
	add_child(studio)
	rig=Node3D.new()
	studio.add_child(rig)
	eye=Camera3D.new()
	eye.set_perspective(rad_to_deg(2.0*atan(float(RES.y)*.5/EYE_Z)),16.0,1630.0)
	eye.keep_aspect=Camera3D.KEEP_HEIGHT
	rig.add_child(eye)
	eye.current=true
	mat=_skin(stage.mid.lerp(stage.dark,.25))
	_construct(mat)
	home=CanvasLayer.new()
	home.name="ChamberComposite"
	home.layer=-7
	add_child(home)
	plate=TextureRect.new()
	plate.name="RoomSurface"
	plate.mouse_filter=Control.MOUSE_FILTER_IGNORE
	plate.texture=studio.get_texture()
	var optical:=ShaderMaterial.new();optical.shader=PRINT
	var stock:Array=stage.lighting.STOCK[stage.zone]
	optical.set_shader_parameter("shadow_tone",Color(stock[0]).lerp(Color(stock[2]),.4))
	optical.set_shader_parameter("light_tone",Color(stock[1]))
	optical.set_shader_parameter("bloom_strength",[.29,.23,.33,.34,.21,.24,.22,.18,.19,.31,.26,.30][stage.zone])
	optical.set_shader_parameter("saturation",[.86,.97,1.09,.85,.93,.90,1.04,.83,.87,1.01,.94,.92][stage.zone])
	plate.material=optical
	plate.expand_mode=TextureRect.EXPAND_IGNORE_SIZE
	plate.stretch_mode=TextureRect.STRETCH_SCALE
	plate.texture_filter=CanvasItem.TEXTURE_FILTER_NEAREST
	plate.size=Vector2(RES)
	home.add_child(plate)
	if stage.eye:stage.eye.force_update_scroll()
	_position_camera(true)

func _free_rig() -> void:
	stage.lighting.shadow_field.clear()
	if home:
		home.hide()
		plate.texture=null
		home.queue_free()
	if studio:
		studio.render_target_update_mode=SubViewport.UPDATE_DISABLED
		studio.queue_free()
	home=null;plate=null;studio=null;rig=null;eye=null
	materials.clear()

func _skin(pigment: Color, authored:=false) -> ShaderMaterial:
	var result:=ShaderMaterial.new()
	result.shader=SKIN
	var film: Array=stage.lighting.STOCK[stage.zone]
	var look: Array=ART.get(stage.zone,[])
	var use_palette:=not authored and not look.is_empty()
	result.set_shader_parameter("base_color",Color(look[0]) if use_palette else pigment)
	result.set_shader_parameter("stone_color",Color(look[1]) if use_palette else pigment.lightened(.10))
	result.set_shader_parameter("rim_color",Color(look[2]) if use_palette else stage.light)
	result.set_shader_parameter("chapter",stage.zone)
	result.set_shader_parameter("key_color",Color(film[1]))
	result.set_shader_parameter("fill_color",Color(film[2]))
	result.set_shader_parameter("deep_color",Color(look[3]) if not look.is_empty() else stage.dark)
	result.set_shader_parameter("family",FAMILIES[stage.zone])
	result.set_shader_parameter("process_model",authored)
	result.set_shader_parameter("spatial_stage",true)
	materials.append(result)
	return result

func _construct(surface: ShaderMaterial) -> void:
	var m:=MeshBuild.new()
	var shafts:=MeshBuild.new()
	var g: Dictionary=stage.geometry
	var grid: Array=stage.blueprint.grid
	var cell:=Vector2(g.cell[0],g.cell[1])
	var cleats:={}
	var vertical:={}
	var walkables:={}
	for edge in g.edges:
		var a:=Vector2i(edge[0][0],edge[0][1])
		var b:=Vector2i(edge[1][0],edge[1][1])
		if a.y==b.y:cleats[Vector2i(mini(a.x,b.x),a.y)]=true
		else:vertical[Vector2i(a.x,mini(a.y,b.y))]=true
	for row in g.beds:
		walkables[Vector2i(row[0],row[1])]=float(row[2])
	var pack: PackedScene
	var file:="res://art/hd2d/stage/zone_%02d.glb"%(stage.zone+1)
	if load_model and "--no-stage-shell" not in OS.get_cmdline_user_args() and ResourceLoader.exists(file):
		pack=load(file) as PackedScene
	for index: Vector2i in walkables:
		var floor_y: float=walkables[index]
		var x:=float(index.x)*cell.x
		var y:=float(index.y)*cell.y+float(g.origin[1])
		var h:=maxf(50.0,floor_y-y)
		var open_left:=cleats.has(index-Vector2i(1,0))
		var open_right:=cleats.has(index)
		var open_top:=vertical.has(index-Vector2i(0,1))
		var open_down:=vertical.has(index)
		var gap:=0.84 if stage.zone in [0,3,7,9,10] else 0.58
		var logic: int=(index.x*17+index.y*31+stage.room*11+stage.zone*13)%11
		var retreat:=BACK_FAR if logic in [2,3,4,6,8,9] else BACK_NEAR-43.0
		# Columns are continuous cut-away space. Ties extend from each real wall
		# toward its remote back face, not a flat picture attached to the camera.
		if not open_left:
			m.volume(Rect2(x,y,8,h),-2.0,retreat-23.0,Color(.54,.17,.18))
		if not open_right:
			m.volume(Rect2(x+cell.x-8.0,y,8,h),-2.0,retreat-23.0,Color(.49,.15,.18))
		if not open_top:
			# Underside divisions keep the false lip well above the play surface.
			m.volume(Rect2(x,y-2,cell.x,5),-6.0,retreat,Color(.50,.21,.13))
			for q in [0.22,.76]:
				m.volume(Rect2(x+cell.x*q-3.0,y+4,6,9),-26.0,retreat,Color(.57,.25,.15))
		# Side facing back into arch + near sill are separate planes. Larger bays
		# give breathing room and moon shafts; enclosed cells feel closer and darker.
		var fill:=Color(.45+fmod(float(logic),3.0)*.065,.17,.08)
		var inset:=cell.x*(.135 if logic%3 else .19)
		var wh:=h*(.64 if logic%3 else .51)
		var wy:=floor_y-wh-h*.13
		var cross:=x+inset
		var width:=cell.x-inset*2
		var luminous:=logic in [1,3,6,8,10]
		if luminous:
			weather_windows.append(AABB(Vector3(cross+4.,wy+5.,retreat+15.),Vector3(width-8.,wh-11.,1.)))
			m.volume(Rect2(x,y,inset, h),retreat+9,retreat-18,fill)
			m.volume(Rect2(x+cell.x-inset,y,inset,h),retreat+7,retreat-18,fill.darkened(.1))
			m.volume(Rect2(cross,y,width,maxf(2.0,wy-y)),retreat+7,retreat-23,fill)
			m.volume(Rect2(cross,wy+wh,width,maxf(2.0,floor_y-(wy+wh))),retreat+8,retreat-24,fill)
			m.volume(Rect2(cross,wy+wh-6,width,6),retreat+25,retreat-15,Color(.81,.36,.27))
			m.volume(Rect2(cross+width*.57,wy,3,wh),retreat+10,retreat-12,Color(.49,.27,.17))
			m.volume(Rect2(cross+width*.10,wy+1,width*.39,wh*.095),retreat-4,retreat-7,Color(.91,.87,.34))
			# Project down and across from the physical slot, toward the deck.
			var source:=Vector2(cross+width*.26,wy+wh*.20)
			sources.append(source)
			if logic in [3,6,8]:
				_shaft(shafts,source,floor_y,retreat,width*.17)
				# Only the aperture with a projected beam reaches the play plane.
				stage.lighting.shadow_field.add(source,clampf(h*.86+cell.x*.54,150.,245.),.94 if stage.zone in [0,3,7] else .78)
		else:
			var back_inset:=width*.12
			m.volume(Rect2(x,y,cell.x,h),retreat-7,retreat-10,fill)
			m.volume(Rect2(x+inset,wy,width,wh),retreat+4,retreat-7,Color(.36,.04,.08))
			m.volume(Rect2(cross+back_inset,wy-1,width-back_inset*1.4,7),retreat+20,retreat-7,Color(.64,.28,.21))
			m.volume(Rect2(cross+back_inset,wy,4,wh),retreat+10,retreat-7,Color(.58,.17,.21))
			var lamp:=Vector2(x+cell.x*.72,floor_y-wh*.72)
			if logic%2==0:
				m.volume(Rect2(lamp-Vector2(5,9),Vector2(10,18)),retreat+23,retreat+4,Color(.59,.30,.32))
				m.volume(Rect2(lamp-Vector2(3,5),Vector2(6,9)),retreat+27,retreat+18,Color(.96,.88,.51))
				sources.append(lamp)
				stage.lighting.shadow_field.add(lamp,clampf(h*.68+cell.x*.56,135.,226.),1.05 if stage.zone in [2,5,8,11] else .91)
		if stage.zone==2:
			_copper_bay(m,x,y,floor_y,cell.x,retreat,logic)
		elif stage.zone in [9,10] and logic not in [3,8,10]:
			_crystal_bay(m,x,y,floor_y,cell.x,retreat,logic)
		if pack and logic in [0,2,4,5,7,9] and not open_down:
			_module(pack,Vector3(x+cell.x*.5,-floor_y,retreat+13.0),Vector3(cell.x,h*gap,cell.x*.98))
		if open_down and luminous:
			m.volume(Rect2(x-1,floor_y-18,4,35),retreat+29,retreat-6,Color(.65,.27,.15))
			side_variation+=1
	# Extrude the actual solid map, not a uniform full-width ground slab. Preserve
	# silhouette by keeping every foreground vertex on exactly the gameplay plane.
	for shape in g.solids:
		var rect:=Rect2(shape[0],shape[1],shape[2],shape[3])
		var rock: bool=g.rock.has(shape)
		var thickness:=maxf(62.0,cell.x*.82) if rock else maxf(92.0,cell.x*1.42)
		m.volume(rect,0,-thickness,Color(.32,.08,.66) if rock else Color(.62,.35,.38))
		if not rock and rect.size.x>=22:
			m.volume(Rect2(rect.position+Vector2(0,2),Vector2(rect.size.x,minf(rect.size.y-2.0,5.0))),.10,-6.0,Color(.74,.41,.28))
		if rect.size.x>=14 and rect.size.y>=8:shutter_candidates.append(rect)
	for rung in g.rungs:
		var rect:=Rect2(rung[0],rung[1],rung[2],rung[3])
		m.volume(rect,0,-52.0,Color(.61,.43,.38))
		for i in range(12,int(rect.size.x)-4,15):
			m.volume(Rect2(rect.position+Vector2(i,2),Vector2(2,rect.size.y-1)),.12,-5.0,Color(.82,.49,.18))
		if rect.size.x>40:shutter_candidates.append(rect)
	for lamp in stage.blueprint.lamps:
		sources.append(Vector2(lamp[0],lamp[1]-22))
	if stage.lighting.shadow_field.emitters.is_empty():
		# A fully enclosed chamber still needs a visible fixture, not a virtual
		# fallback direction. Build its bracket, warm filament and play-plane pool.
		var lamp:Vector2=stage.anchor("west")+Vector2(28,-55)
		m.volume(Rect2(lamp-Vector2(5,9),Vector2(10,18)),-73.,-95.,Color(.59,.30,.32))
		m.volume(Rect2(lamp-Vector2(3,5),Vector2(6,9)),-69.,-79.,Color(.96,.88,.51))
		stage.lighting.shadow_field.add(lamp,165.,.94)
		sources.append(lamp)
	max_triangles=m.points.size()/3
	rig.add_child(m.make(surface))
	if not shafts.points.is_empty():
		var smoke:=ShaderMaterial.new()
		smoke.shader=FOG
		smoke.set_shader_parameter("shaft_color",Color("#ffbd72") if stage.zone==2 else Color(stage.lighting.STOCK[stage.zone][1]))
		var mist:=shafts.make(smoke)
		mist.name="WindowCaustics"
		rig.add_child(mist)

func _shaft(m: RefCounted, source: Vector2, bottom: float, back: float, radius: float) -> void:
	var a:=Vector3(source.x,-source.y,back+12.0)
	var b:=Vector3(source.x+24.0,-bottom+2.0,-39.0)
	var beam:=Color(1,1,1,.17 if stage.zone==2 else .14)
	# Wide translucent haze and thin core use graded edge alpha, not an opaque line.
	for sign_v in [-1,1]:
		var side:=float(sign_v)
		var elbow:=Vector3(side*radius*1.1,0,0)
		var footprint:=Vector3(side*(radius*2.3+6.0),0,0)
		for band in 2:
			var soft:=1.0 if band==0 else .37
			var uv0:=a+elbow*soft
			var uv1:=b+footprint*soft
			m.vertex(a,Vector3.BACK,beam)
			m.vertex(uv0,Vector3.BACK,Color(1,1,1,.003))
			m.vertex(uv1,Vector3.BACK,Color(1,1,1,0))
			m.vertex(a,Vector3.BACK,beam)
			m.vertex(uv1,Vector3.BACK,Color(1,1,1,0))
			m.vertex(b,Vector3.BACK,Color(1,1,1,.015))
func _copper_bay(m: RefCounted,x: float,y: float,bottom: float,w: float,z: float,logic: int) -> void:
	var rail:=Color(.47,.52,.42)
	var strap:=Color(.70,.61,.31)
	var deck:=bottom-16.0
	if logic in [0,1,2,4,7,8]:
		for n in 2:
			var yp:=deck-float(n)*13.0
			m.volume(Rect2(x+4,yp-2,w-8,6),z+26.0,z+16.0,rail)
			m.volume(Rect2(x+5,yp-2,w-10,2),z+29.0,z+27.0,strap)
			for i in [.18,.79]:
				m.volume(Rect2(x+w*i-2.0,yp-3,4,8),z+33.0,z+24.0,strap)
	if logic in [2,5,7,9]:
		m.volume(Rect2(x+w*.12,y,w*.12,bottom-y-11),z+24.0,z+7.0,rail)
		m.volume(Rect2(x+w*.125,y,w*.038,bottom-y-11),z+26.0,z+24.0,strap)
func _crystal_bay(m: RefCounted,x: float,y: float,bottom: float,w: float,z: float,logic: int) -> void:
	for i in 3:
		var q:=x+w*(.16+.23*i)
		var h:=clampf((bottom-y)*(.24+((i+logic)%4)*.105),22.0,70.0)
		var a:=Vector3(q,-bottom,z+21)
		var b:=a+Vector3(13.0,0.0,-10)
		var c:=a+Vector3(17.0,h,-25)
		var d:=a+Vector3(-7.0,12.0,5.0)
		var e:=a+Vector3(3.5,h*.61,11.0)
		m.face(a,e,c,d,Vector3(-.31,.22,.90).normalized(),Color(.52,.22,.58))
		m.face(a,b,c,e,Vector3(.63,.27,.55).normalized(),Color(.78,.60,.34))
		m.face(d,c,c+Vector3(-6,-12,-4),d,Vector3(-.4,.33,.75).normalized(),Color(.43,.19,.64))

func _module(scene: PackedScene, at: Vector3, world_scale: Vector3) -> void:
	var obj:=scene.instantiate() as Node3D
	if not obj:return
	rig.add_child(obj)
	obj.position=at
	obj.scale=world_scale
	var items:=obj.find_children("*","MeshInstance3D",true,false)
	if obj is MeshInstance3D:items.append(obj)
	for node: MeshInstance3D in items:
		if not node.mesh:continue
		node.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		for i in node.mesh.get_surface_count():
			var material:=node.mesh.surface_get_material(i) as StandardMaterial3D
			var color: Color=material.albedo_color if material else stage.mid
			node.set_surface_override_material(i,_model_pigment(color))
	module_count+=1

func _model_pigment(color: Color) -> ShaderMaterial:
	for m: ShaderMaterial in materials:
		if bool(m.get_shader_parameter("process_model")) and m.get_shader_parameter("base_color")==color:return m
	return _skin(color,true)

func _process(_dt: float) -> void:
	if enabled and is_instance_valid(stage.eye):
		_position_camera(false)

func _position_camera(force: bool) -> void:
	var center: Vector2=stage.eye.get_screen_center_position().round()
	# Chamber occlusion is optical art. The retained 3D target is invalidated
	# by the camera, not each actor or a moving shadow emitter.
	if not force and center==last_center:return
	var pick:=current_source
	if force or not backdrop_anchor.is_finite() or center.distance_squared_to(backdrop_anchor)>=576.:
		backdrop_anchor=center
		var actor_pos:Vector2=stage.player.global_position
		var best:=INF if not pick.is_finite() else pick.distance_squared_to(actor_pos)*.64
		for p in sources:
			var d:=p.distance_squared_to(actor_pos)
			if d<best:pick=p;best=d
		if pick!=current_source:
			current_source=pick
			_select_shutters(pick,center)
	last_center=center
	eye.position=Vector3(center.x,-center.y,EYE_Z)
	studio.render_target_update_mode=SubViewport.UPDATE_ONCE
	render_count+=1

func _select_shutters(key: Vector2, view: Vector2) -> void:
	stage.lighting.room_key=key
	var nearby: Array[Rect2]=[]
	var actor_mid:Vector2=stage.player.global_position-Vector2(0,24)
	var guide:=Rect2(key,Vector2.ZERO).expand(actor_mid).grow(52)
	for r in shutter_candidates:
		if r.intersects(guide) and not r.grow(4).has_point(key):
			nearby.append(r)
	nearby.sort_custom(func(a: Rect2,b: Rect2) -> bool:
		return (a.get_center().distance_to(key)+a.get_center().distance_to(view)*0.35)<(b.get_center().distance_to(key)+b.get_center().distance_to(view)*0.35))
	var rows:=PackedVector4Array()
	for i in 6:
		var r:=nearby[i].grow(-.40) if i<nearby.size() else Rect2(-999999,-999999,1,1)
		rows.push_back(Vector4(r.position.x,r.position.y,r.end.x,r.end.y))
	var cuts: Array[ShaderMaterial]=materials.duplicate()
	cuts.append_array(stage.lighting.source_tints)
	for m: ShaderMaterial in cuts:
		m.set_shader_parameter("room_key_xy",key)
		m.set_shader_parameter("room_shutters",rows)

func cue_alignment_error(world_point: Vector2) -> float:
	if not eye:return 0.0
	var screen:=eye.unproject_position(Vector3(world_point.x,-world_point.y,0))
	return screen.distance_to(world_point-last_center+Vector2(RES)*.5)
