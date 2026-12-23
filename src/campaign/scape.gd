extends Node2D
## Two independent, retained far planes. World-space background walls occlude
## them in closed chambers. Only the modest particle list issues per-frame draws.
const Horizon := preload("res://src/campaign/hollow_horizon.gd")
var stage: Node2D
var foreground := false
var zone: int
var light: Color
var t:=0.0
var offset:=Vector2.ZERO
var flecks: Array[Vector3]=[]
var distance_bands: Array[Node2D]=[]
var distant: Sprite2D
var distant_home:=Vector2.ZERO

func _ready() -> void:
	zone=stage.zone
	light=stage.light
	texture_filter=CanvasItem.TEXTURE_FILTER_NEAREST
	if not foreground:
		for i in 2:
			var prop:=Horizon.new()
			prop.zone=zone;prop.dark=stage.dark;prop.light=light;prop.band=i
			add_child(prop)
			stage.lighting.sky(prop)
			distance_bands.append(prop)
			prop.z_index=-2+i
		if stage.diorama:
			distant=Sprite2D.new()
			distant.name="DistantLandmark"
			distant.centered=true
			distant_home=Vector2(138 if stage.room%2 else 321,133 if stage.zone in [3,7,10] else 150)
			add_child(distant)
			stage.diorama.image_changed.connect(_paint_landmark)
			_paint_landmark(stage.diorama.current_plate,stage.diorama.grade)
	else:
		var r:=RandomNumberGenerator.new()
		r.seed=zone*4129+stage.room
		for i in (18 if zone in [1,5,7,9,11] else 13):
			flecks.append(Vector3(r.randf_range(0,495),r.randf_range(0,290),r.randf_range(.30,1)))

func _process(delta: float) -> void:
	var camera:=get_viewport().get_camera_2d()
	if camera==null:return
	t+=delta
	offset=camera.get_screen_center_position()-Vector2(240,135)
	if foreground:
		queue_redraw()
	else:
		if distant and distant.visible:
			var parallax: Vector2=Vector2(clampf(offset.x*.075,-60,60),clampf(offset.y*.047,-25,25)) if stage.lighting.grade==2 and stage.eye.allow_shake else Vector2.ZERO
			distant.position=(distant_home-parallax).round()
		for i in distance_bands.size():
			var fx:=.105 if i==0 else .252
			var fy:=.048 if i==0 else .105
			distance_bands[i].position=Vector2(clampf(-offset.x*fx,-577,577),clampf(-offset.y*fy,-86,86)).round()

func _paint_landmark(image: Texture2D,mode: int) -> void:
	distant.visible=mode>0 and image!=null
	if not distant.visible:
		distant.texture=null
		return
	distant.texture=image
	var size:=image.get_size()
	distant.scale=Vector2.ONE*(205.0/maxf(size.x,size.y))
	distant.position=distant_home
	distant.self_modulate=Color(stage.mid.lerp(Color.WHITE,.62),.61)

func _draw() -> void:
	if not foreground:return
	if stage.lighting.grade==2 and stage.weather:return
	for f in flecks:
		var sx: float=[5,4,4,18,4,28,11,45,3,3,2,8][zone]
		var sy: float=[9,-6,-13,13,-10,4,12,19,-7,-4,2,-6][zone]
		var p:=Vector2(fposmod(f.x-t*sx*f.z+sin(t*.7+f.y)*5-offset.x*.38,495)-6,fposmod(f.y+t*sy*f.z-offset.y*.35,287)-6).round()
		var c:=Color(light,(.20+.08*sin(t*1.4+f.x))*f.z)
		if zone in [5,7]: draw_line(p,p+Vector2(4,-1 if zone==7 else 0),c,1)
		elif zone in [0,1,6]: draw_rect(Rect2(p,Vector2(2,1)),c)
		else: draw_rect(Rect2(p,Vector2(1,2 if zone==4 else 1)),c)
