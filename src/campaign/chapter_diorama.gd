extends Node2D
## One chapter landmark, one tiny render target shared by the room's architectural
## openings. No 3D collision, fullscreen viewport, or second copy of the game.
const Bay := preload("res://src/campaign/diorama_bay.gd")
const DISTANCE := preload("res://shaders/diorama_distance.gdshader")
const TARGET := Vector2i(224,168)
const ASSET := "res://art/hd2d/landmarks/zone_%02d."
var stage: Node2D
var studio: SubViewport
var camera: Camera3D
var pivot := Vector3.ZERO
var distance := 12.0
signal image_changed(image: Texture2D, mode: int)
var current_plate: Texture2D
var baked: Texture2D
var prop: Node3D
var bays: Array[Node2D] = []
var points: Array[Vector2] = []
var tick := 0.0
var angle_slot := -100
var grade := -1
var redraws := 0
var active_key := Vector2(INF, INF)

func setup(s: Node2D, initial_grade: int) -> void:
	stage=s
	name="ChapterDiorama"
	z_index=-5
	texture_filter=CanvasItem.TEXTURE_FILTER_NEAREST
	var file:=ASSET % (int(s.zone)+1)
	if ResourceLoader.exists(file+"png"):
		baked=load(file+"png")
	var geometry: Dictionary=s.geometry
	var cell:=Vector2(geometry.cell[0],geometry.cell[1])
	# Site the scenery at authored landmarks (including the boss), not a fixed
	# wallpaper, a row of cloned buildings, or a camera-attached moving prop.
	var sites: Array=[s.anchor("west"),s.anchor("roof"),s.anchor("gallery"),s.anchor("east")]
	if s.room==3:
		# Stage left of the duel, on the same bed. Never use the boss head / warning
		# anchor itself as the vanishing point for a bright furnace or loom.
		sites.push_front(Vector2(s.blueprint.arena[0]-cell.x*.80,s.blueprint.arena[1]))
	var air:=ShaderMaterial.new()
	air.shader=DISTANCE
	air.set_shader_parameter("shoulder",.56 if s.room==3 else .72)
	air.set_shader_parameter("haze",.26 if s.room==3 else .15)
	var homes: Array[Vector2i]=[]
	for site: Vector2 in sites:
		var best:=Vector2i(-1,-1)
		var pos:=Vector2.ZERO
		var metric:=INF
		for bed in geometry.beds:
			var ij:=Vector2i(bed[0],bed[1])
			var p:=Vector2((ij.x+.5)*cell.x,bed[2])
			var d:=p.distance_squared_to(site)
			if d<metric:
				best=ij; pos=p; metric=d
		if best in homes:continue
		var overlap:=false
		for old in points:
			if absf(old.x-pos.x)<cell.x*1.4 and absf(old.y-pos.y)<cell.y*.7:overlap=true
		if overlap:continue
		homes.append(best)
		points.append(pos)
		var b:=Bay.new()
		b.position=pos
		b.zone=s.zone
		b.hero=bays.is_empty()
		b.span=minf(cell.x*1.19,150.0)
		b.sky=Color(s.lighting.STOCK[s.zone][1])
		b.mid=s.mid
		b.ink=s.dark
		b.plate=baked
		b.material=air
		for door in s.exits:
			var gate: Vector2=door.at
			if absf(gate.x-pos.x)<cell.x*.66 and absf(gate.y-pos.y)<37:
				b.frieze=true
				break
		add_child(b)
		bays.append(b)
	apply_grade(initial_grade)

func _build_studio() -> void:
	if studio or DisplayServer.get_name()=="headless":return
	var file:=(ASSET % (int(stage.zone)+1))+"glb"
	if not ResourceLoader.exists(file):return
	var packed:=load(file) as PackedScene
	if not packed:return
	studio=SubViewport.new()
	studio.name="LandmarkStudio"
	studio.size=TARGET
	studio.own_world_3d=true
	studio.transparent_bg=true
	studio.render_target_update_mode=SubViewport.UPDATE_DISABLED
	studio.msaa_3d=Viewport.MSAA_DISABLED
	studio.positional_shadow_atlas_size=0
	studio.gui_disable_input=true
	studio.physics_object_picking=false
	add_child(studio)
	var root:=Node3D.new()
	studio.add_child(root)
	prop=packed.instantiate() as Node3D
	root.add_child(prop)
	var bounds:=AABB()
	var first:=true
	var instances:=prop.find_children("*","MeshInstance3D",true,false)
	if prop is MeshInstance3D: instances.append(prop)
	for m: MeshInstance3D in instances:
		var box: AABB=m.global_transform*m.get_aabb()
		bounds=box if first else bounds.merge(box)
		first=false
	if first:
		studio.queue_free(); studio=null; prop=null
		return
	pivot=bounds.get_center()
	distance=maxf(5.0,bounds.size.length()*2.2)
	var env:=Environment.new()
	env.background_mode=Environment.BG_COLOR
	env.background_color=Color(0,0,0,0)
	env.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color=stage.mid.lerp(Color.WHITE,.65)
	env.ambient_light_energy=.75
	env.reflected_light_source=Environment.REFLECTION_SOURCE_DISABLED
	var world:=WorldEnvironment.new()
	world.environment=env
	root.add_child(world)
	var key:=DirectionalLight3D.new()
	key.light_color=Color(stage.lighting.STOCK[stage.zone][1])
	key.light_energy=1.45
	# A broad, stable modeled key and cool rim keep the normal directions readable;
	# contact / cast ink is painted at the base, without shadow maps or Forward+.
	root.add_child(key)
	key.look_at_from_position(pivot+Vector3(-5,8,7),pivot,Vector3.UP)
	var rim:=DirectionalLight3D.new()
	rim.light_color=Color(stage.lighting.SHELL[stage.zone][4])
	rim.light_energy=.61
	root.add_child(rim)
	rim.look_at_from_position(pivot+Vector3(5,3,-4),pivot,Vector3.UP)
	camera=Camera3D.new()
	camera.projection=Camera3D.PROJECTION_ORTHOGONAL
	camera.size=maxf(bounds.size.y+bounds.size.z*.22,(bounds.size.x+bounds.size.z*.45)*.75)*1.12
	root.add_child(camera)
	camera.current=true
	pose(0)

func pose(slot: int) -> void:
	if not studio:return
	angle_slot=slot
	var a:=deg_to_rad(13.0+float(slot)*2.5)
	camera.look_at_from_position(pivot+Vector3(sin(a),.205,cos(a)).normalized()*distance,pivot,Vector3.UP)
	studio.render_target_update_mode=SubViewport.UPDATE_ONCE
	redraws+=1

func apply_grade(mode: int) -> void:
	grade=mode
	visible=grade>0
	if grade==2:
		_build_studio()
	elif studio:
		# Release the target, world and imported mesh on both cheaper tiers.
		studio.queue_free()
		studio=null;prop=null;camera=null;angle_slot=-100
	var image: Texture2D=studio.get_texture() if studio else baked
	for b in bays:
		b.plate=image
		b.quiet=grade!=2
		b.queue_redraw()
	current_plate=image
	image_changed.emit(image,grade)
	set_process(visible)

func _process(delta: float) -> void:
	tick+=delta
	if tick<.10 or not stage.eye:return
	tick=0
	var at: Vector2=stage.eye.get_screen_center_position()
	var best:=INF
	var nearest:=Vector2.ZERO
	for p in points:
		var d:=at.distance_squared_to(p)
		if d<best:best=d;nearest=p
	var key:=nearest+Vector2(-34,-63)
	if key!=active_key:
		active_key=key
		for mat in stage.lighting.source_tints:
			mat.set_shader_parameter("set_key",key)
	if not studio:return
	var slot:=clampi(roundi((at.x-nearest.x)/28.0),-4,4) if stage.eye.allow_shake else 0
	# Never update continually at rest. Photography is disabled with shake/reduced
	# motion; soft mode uses a single offline frame independent of the view.
	if slot!=angle_slot:pose(slot)

