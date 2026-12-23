extends RefCounted
## The two materials are shared by one room, including later waves. The optional
## back-buffer read sits between retained terrain (-4) and combat cues (-1 or above).
const SCENERY := preload("res://shaders/chapter_scenery.gdshader")
const ACTOR := preload("res://shaders/chapter_actor.gdshader")
const CREATURE := preload("res://shaders/creature_enamel.gdshader")
enum {OFF, SOFT, ATMOSPHERE}
signal grade_changed(mode: int)
# Each chapter's creature surface: family, shadow, body, highlight, glaze, spill threshold.
# Artistic ramps remain separate from UI colors and the actor exposure.
const SHELL := [
	[0,"192936","577887","cbece3","b0edff",.25], # ceramic and jade
	[3,"1c3432","3b7865","c6df9d","b5ffb0",.27], # living moss
	[1,"321d26","a85637","ffc779","ffb266",.29], # aged copper
	[0,"242b46","7485a4","e2f7fb","d1efff",.27], # glazed ice
	[4,"14293a","3c7486","a8e9d5","87efff",.27], # tide-worn stone
	[1,"372d3a","a16e48","ffdf89","ffd08c",.30], # gilded sand
	[3,"361f34","a85365","ffc3ab","ff97b0",.28], # scarlet bark
	[4,"253243","4e768a","d3e6ed","a1d0ff",.28], # wet storm masonry
	[4,"213641","547775","dcbf82","f0cc95",.27], # vellum and bronze
	[2,"27243d","725782","e0ceff","dcbcff",.27], # amethyst faces
	[2,"252439","587087","efdbab","cfccff",.27], # star quartz
	[1,"402c47","a57187","fddcaa","ffcbb1",.28], # gold thread and enamel
]
var biome:=0
var grade := ATMOSPHERE
var spatial_stage:=false
var room_key:=Vector2(INF,INF) # Optical backdrop only, never an actor shadow source.
var shadow_field:=preload("res://src/campaign/shadow_field.gd").new()
var profile: Array
var creature: Array[ShaderMaterial]=[]
var source_tints: Array[ShaderMaterial]=[]
# Shadow ink, directional key, and reflected floor light. Palette is deliberately
# not copied from the HUD accent: an amber prompt is not an amber atmosphere.
const STOCK := [
	["172542","c2e6fa","888cae",1.04], # lunar porcelain: silver / indigo
	["0f302e","c0eac4","7fa6a7",1.03], # luminous grove
	["312433","ffd1a2","b98480",1.07], # copper: furnace / oxide
	["283449","e7f1ff","a0b3ca",1.03], # frost bell
	["13283b","b6eae5","76a7bf",1.05], # tide hall
	["382e37","ffe0ac","c4a095",1.03], # sand wheel
	["322333","f8c4ba","b58ba6",1.05], # scarlet garden
	["1d3046","c5dfec","87a9bc",1.04], # storm islands
	["182c36","ead8b3","8caeb2",1.04], # archive
	["23203c","d8d6ff","a392bb",1.05], # crystal: silver facets / violet
	["22273f","e8d8bb","a198bd",1.04], # star tower
	["33283e","ffe3cb","bc9db8",1.05], # dawn loom
]
var actor:=ShaderMaterial.new()
var scenery:=ShaderMaterial.new()
var pass_rect:=ColorRect.new()
var sprites: Array[WeakRef]=[]
var roles: Array[int]=[]
var walls: Array[CanvasItem]=[]
var far_bands: Array[CanvasItem]=[]
var floors: Array[CanvasItem]=[]
var enabled:=true
var ink: Color

func install(stage, mode: int) -> void:
	grade=clampi(mode,OFF,ATMOSPHERE)
	biome=stage.zone
	enabled=grade!=OFF
	var film: Array=STOCK[stage.zone]
	profile=SHELL[stage.zone]
	ink=Color(film[0])
	actor.shader=ACTOR
	scenery.shader=SCENERY
	var l: Array=stage.blueprint.lamps
	var a:=Vector2(l[0][0],l[0][1]-24)
	var b:=Vector2(l[1][0],l[1][1]-24)
	for i in 4:
		var relief:=ShaderMaterial.new()
		relief.shader=CREATURE
		relief.set_shader_parameter("family",int(profile[0]))
		relief.set_shader_parameter("shell_dark",Color(profile[1]))
		relief.set_shader_parameter("shell_mid",Color(profile[2]))
		relief.set_shader_parameter("shell_high",Color(profile[3]))
		relief.set_shader_parameter("glazing",Color(profile[4]))
		relief.set_shader_parameter("relief_scale",[1.0,.90,1.14,1.60][i])
		relief.set_shader_parameter("authored_ink",1.0)
		relief.set_shader_parameter("cold_contour",.66 if stage.zone==3 else .51 if stage.zone in [7,9] else .0)
		creature.append(relief)
	source_tints.assign([actor,scenery])
	source_tints.append_array(creature)
	for mat in source_tints:
		mat.set_shader_parameter("glare_light",Color(profile[4]))
		mat.set_shader_parameter("halation_cut",float(profile[5]))
		mat.set_shader_parameter("atmosphere",grade==ATMOSPHERE)
		mat.set_shader_parameter("sky_ink",ink)
		mat.set_shader_parameter("key_light",Color(film[1]))
		mat.set_shader_parameter("ground_bounce",Color(film[2]))
		mat.set_shader_parameter("exposure",float(film[3]))
		mat.set_shader_parameter("pool_a",a)
		mat.set_shader_parameter("pool_b",b)
		mat.set_shader_parameter("bed_range",Vector2(stage.terrain_bounds.position.y,stage.terrain_bounds.end.y))
	# An oversized world-space canvas rect is clipped by the game viewport.
	# No SubViewport, mip chain, blur, duplicate scene tree or screen-locked vignette.
	pass_rect.name="SceneryPrint"
	pass_rect.z_index=-3
	pass_rect.mouse_filter=Control.MOUSE_FILTER_IGNORE
	var cover: Rect2=stage.terrain_bounds.grow(512)
	pass_rect.position=cover.position
	pass_rect.size=cover.size
	pass_rect.material=scenery
	pass_rect.visible=enabled
	stage.add_child(pass_rect)

func wall_tint() -> Color:
	return Color(.81,.82,.85) if grade==ATMOSPHERE else Color(.90,.90,.93) if enabled else Color.WHITE

func far_tint() -> Color:
	return Color(1.06,1.09,1.125) if grade==ATMOSPHERE else Color(1.02,1.025,1.035) if enabled else Color.WHITE

func scene_wall(item: CanvasItem) -> void:
	walls.append(item)
	item.self_modulate=wall_tint()

func sky(item: CanvasItem) -> void:
	far_bands.append(item)
	item.self_modulate=far_tint()

func material_for(role: int) -> ShaderMaterial:
	if not enabled: return null
	if grade==ATMOSPHERE and role>=0 and role<creature.size():return creature[role]
	return actor

func paint_sprite(sprite: CanvasItem,role := -1) -> void:
	# Dead waves must not build up weak handles in a long-running trial.
	if sprites.size()>16:
		for i in range(sprites.size()-1,-1,-1):
			if sprites[i].get_ref()==null:
				sprites.remove_at(i)
				roles.remove_at(i)
	sprites.append(weakref(sprite))
	roles.append(role)
	sprite.material=material_for(role)

func set_grade(mode: int) -> void:
	grade=clampi(mode,OFF,ATMOSPHERE)
	enabled=grade!=OFF
	pass_rect.visible=enabled
	for mat in source_tints:mat.set_shader_parameter("atmosphere",grade==ATMOSPHERE)
	grade_changed.emit(grade)
	for item in floors:item.queue_redraw()
	for item in walls:
		item.self_modulate=wall_tint()
		item.queue_redraw()
	for item in far_bands:item.self_modulate=far_tint()
	for i in range(sprites.size()-1,-1,-1):
		var sprite:=sprites[i].get_ref() as CanvasItem
		if sprite:sprite.material=material_for(roles[i])
		else:
			sprites.remove_at(i)
			roles.remove_at(i)
