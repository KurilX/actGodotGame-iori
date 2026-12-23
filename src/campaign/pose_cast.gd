extends Node2D
## Project the displayed alpha/pose; never a second CharacterBody or per-light map.
const FILM:=preload("res://shaders/pose_shadow.gdshader")
var source:Node2D
var contact:Node2D
var film:=ShaderMaterial.new()
var tex:Texture2D
var projected:=PackedVector2Array()
var uvs:=PackedVector2Array()
var solid:=PackedColorArray([Color.WHITE])
func _ready()->void:
	film.shader=FILM;material=film;texture_filter=CanvasItem.TEXTURE_FILTER_NEAREST
	z_index=-1;hide()
func refresh(height:float,lamp:Vector2,limits:Vector2,intensity:float)->void:
	if not is_instance_valid(source) or intensity<=.02:hide();return
	var flip:=false
	var flipv:=false
	var shape:Rect2
	if source is AnimatedSprite2D:
		var s:=source as AnimatedSprite2D
		if not s.sprite_frames or not s.sprite_frames.has_animation(s.animation):hide();return
		tex=s.sprite_frames.get_frame_texture(s.animation,s.frame)
		if not tex:hide();return
		shape=Rect2(s.offset-tex.get_size()*.5 if s.centered else s.offset,tex.get_size())
		flip=s.flip_h;flipv=s.flip_v
	elif source is Sprite2D:
		var s:=source as Sprite2D
		tex=s.texture
		if not tex:hide();return
		shape=s.get_rect();flip=s.flip_h;flipv=s.flip_v
	else:hide();return
	var dx:=contact.global_position.x-lamp.x if lamp.is_finite() else 70.0
	var dy:=absf(contact.global_position.y-lamp.y) if lamp.is_finite() else 80.0
	var skew:=clampf(dx/maxf(45,dy),-1.02,1.02)
	var tip:=Vector2(skew*.48,-.18-absf(skew)*.035)
	var origin:Vector2=contact.body.global_position
	projected.clear();uvs.clear()
	for corner in [Vector2.ZERO,Vector2.RIGHT,Vector2.ONE,Vector2.DOWN]:
		var v:Vector2=source.to_global(shape.position+shape.size*corner)-origin
		projected.append(Vector2(v.x,0)+tip*(height-v.y))
		uvs.append(Vector2(1.-corner.x if flip else corner.x,1.-corner.y if flipv else corner.y))
	film.set_shader_parameter("wall_limits",limits)
	var zone:int=contact.room_light.biome if contact.room_light else 0
	var opaque:=.47 if zone in [0,3,7] else .57 if zone in [2,5,9] else .52
	film.set_shader_parameter("opacity",opaque*(.16+.84*intensity))
	film.set_shader_parameter("pigment",contact.ink.lerp(Color("3f4462"),.58))
	show();queue_redraw()
func _draw()->void:
	if tex and projected.size()==4:draw_polygon(projected,solid,uvs,tex)
