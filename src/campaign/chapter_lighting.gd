extends RefCounted
## The two materials are shared by one room, including later waves. The optional
## back-buffer read sits between retained terrain (-4) and combat cues (-1 or above).
const SCENERY := preload("res://shaders/chapter_scenery.gdshader")
const ACTOR := preload("res://shaders/chapter_actor.gdshader")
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
var walls: Array[CanvasItem]=[]
var far_bands: Array[CanvasItem]=[]
var floors: Array[CanvasItem]=[]
var enabled:=true
var ink: Color

func install(stage, on: bool) -> void:
	enabled=on
	var film: Array=STOCK[stage.zone]
	ink=Color(film[0])
	actor.shader=ACTOR
	scenery.shader=SCENERY
	var l: Array=stage.blueprint.lamps
	var a:=Vector2(l[0][0],l[0][1]-24)
	var b:=Vector2(l[1][0],l[1][1]-24)
	for mat in [actor,scenery]:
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

func scene_wall(item: CanvasItem) -> void:
	walls.append(item)
	item.self_modulate=Color(.90,.90,.93) if enabled else Color.WHITE

func sky(item: CanvasItem) -> void:
	far_bands.append(item)
	item.self_modulate=Color(1.02,1.025,1.035) if enabled else Color.WHITE

func paint_sprite(sprite: CanvasItem) -> void:
	# Dead waves must not build up weak handles in a long-running trial.
	if sprites.size()>16:
		for i in range(sprites.size()-1,-1,-1):
			if sprites[i].get_ref()==null:sprites.remove_at(i)
	sprites.append(weakref(sprite))
	sprite.material=actor if enabled else null

func toggle(on: bool) -> void:
	enabled=on
	pass_rect.visible=on
	for item in floors:item.queue_redraw()
	for item in walls:
		item.self_modulate=Color(.90,.90,.93) if on else Color.WHITE
		item.queue_redraw()
	for item in far_bands:item.self_modulate=Color(1.02,1.025,1.035) if on else Color.WHITE
	for i in range(sprites.size()-1,-1,-1):
		var sprite:=sprites[i].get_ref() as CanvasItem
		if sprite:sprite.material=actor if on else null
		else:sprites.remove_at(i)
