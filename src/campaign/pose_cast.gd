extends Node2D
## One retained pose polygon and one shared material. Clip the actual quad to the
## current receiver in CPU space; no unique per-actor material, light map or pass.
const FILM:=preload("res://shaders/pose_shadow.gdshader")
const CORNERS:=[Vector2.ZERO,Vector2.RIGHT,Vector2.ONE,Vector2.DOWN]
static var film:ShaderMaterial
var source:Node2D
var contact:Node2D
var tex:Texture2D
var projected:=PackedVector2Array()
var uvs:=PackedVector2Array()
var clipped:=PackedVector2Array()
var clipped_uvs:=PackedVector2Array()
var scratch:=PackedVector2Array()
var scratch_uvs:=PackedVector2Array()
var solid:=PackedColorArray([Color.WHITE])
var last_xform:=Transform2D.IDENTITY
var last_shape:=Rect2()
var last_height:=-INF
var last_limits:=Vector2.INF
var last_tip:=Vector2.INF
var last_flip:=-1
var rebuild_count:=0

func _ready()->void:
	if not film:
		film=ShaderMaterial.new()
		film.shader=FILM
	material=film;texture_filter=CanvasItem.TEXTURE_FILTER_NEAREST
	z_index=-1;hide()

func refresh(height:float,light:Vector3,limits:Vector2,near:float)->void:
	if not is_instance_valid(source) or near*light.z<=.035:hide();return
	var next_tex:Texture2D
	var flip:=0
	var shape:Rect2
	if source is AnimatedSprite2D:
		var s:=source as AnimatedSprite2D
		if not s.sprite_frames or not s.sprite_frames.has_animation(s.animation):hide();return
		next_tex=s.sprite_frames.get_frame_texture(s.animation,s.frame)
		if not next_tex:hide();return
		shape=Rect2(s.offset-next_tex.get_size()*.5 if s.centered else s.offset,next_tex.get_size())
		flip=int(s.flip_h)+2*int(s.flip_v)
	elif source is Sprite2D:
		var s:=source as Sprite2D
		next_tex=s.texture
		if not next_tex:hide();return
		shape=s.get_rect();flip=int(s.flip_h)+2*int(s.flip_v)
	else:hide();return
	var relative:=source.global_transform
	relative.origin=(relative.origin-contact.global_position).snapped(Vector2(.5,.5))
	var tip:=Vector2(light.x,light.y).snapped(Vector2(.0125,.00625))
	height=snappedf(height,.5)
	# A distant wall cannot change a 96px silhouette even as the actor crosses
	# floor tiles; avoid invalidating otherwise identical geometry.
	limits=limits.clamp(Vector2(-96.,-96.),Vector2(96.,96.))
	if next_tex!=tex or flip!=last_flip or relative!=last_xform or shape!=last_shape or height!=last_height or tip!=last_tip or limits!=last_limits:
		tex=next_tex;last_flip=flip;last_xform=relative;last_shape=shape;last_height=height;last_tip=tip;last_limits=limits
		projected.clear();uvs.clear()
		for corner:Vector2 in CORNERS:
			var v:=relative*(shape.position+shape.size*corner)
			projected.append(Vector2(v.x,0)-tip*v.y)
			uvs.append(Vector2(1.-corner.x if flip&1 else corner.x,1.-corner.y if flip&2 else corner.y))
		scratch.clear();scratch_uvs.clear();clipped.clear();clipped_uvs.clear()
		_clip(projected,uvs,scratch,scratch_uvs,limits.x,1.)
		_clip(scratch,scratch_uvs,clipped,clipped_uvs,limits.y,-1.)
		rebuild_count+=1
		queue_redraw()
	var zone:int=contact.room_light.biome if contact.room_light else 0
	var opaque:=.52 if zone in [0,3,7] else .64 if zone in [2,5,9] else .57
	var tone:Color=contact.ink.lerp(Color("3f4462"),.58)
	tone.a=snappedf(opaque*near*sqrt(light.z),.015625)
	if self_modulate!=tone:self_modulate=tone
	visible=clipped.size()>=3

func _clip(p:PackedVector2Array,uv:PackedVector2Array,out:PackedVector2Array,tuv:PackedVector2Array,edge:float,side:float)->void:
	if p.is_empty():return
	var j:=p.size()-1
	for i in p.size():
		var inside:bool=(p[i].x-edge)*side>=0.
		var prev:bool=(p[j].x-edge)*side>=0.
		if inside!=prev:
			var t:float=inverse_lerp(p[j].x,p[i].x,edge)
			out.append(p[j].lerp(p[i],t));tuv.append(uv[j].lerp(uv[i],t))
		if inside:
			out.append(p[i]);tuv.append(uv[i])
		j=i

func _draw()->void:
	if tex and clipped.size()>=3:draw_polygon(clipped,solid,clipped_uvs,tex)
