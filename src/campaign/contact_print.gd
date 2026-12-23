extends Node2D
## A small stepped contact print; never a floating blob attached to a sprite.
## Query solid layer 1 only. A missing support (shaft, retracting deck, large jump)
## gives no print. Clip all rows to the ONE surface actually found under the feet.
const REACH := 60.0
const PoseCast:=preload("res://src/campaign/pose_cast.gd")
const LIT_REACH:=114.0
var sprite:Node2D
var silhouette:Node2D
var body: CharacterBody2D
var half_width:=11.0
var ink:=Color("#172038")
var bounds:=Vector2.ZERO
var strength:=0.0
var cast_light:=false
var room_light: RefCounted
var span:=0
var ray:=PhysicsRayQueryParameters2D.new()

func setup(owner_body: CharacterBody2D, width: float, color: Color) -> void:
	body=owner_body
	half_width=width
	ink=color.darkened(.46)

func _ready() -> void:
	top_level=true
	z_as_relative=false
	z_index=2
	visible=false
	ray.collision_mask=1
	ray.collide_with_areas=false
	ray.hit_from_inside=false
	process_physics_priority=5
	silhouette=PoseCast.new();silhouette.name="PoseOnReceiver";silhouette.source=sprite;silhouette.contact=self
	add_child(silhouette)

func _physics_process(_dt: float) -> void:
	if not is_instance_valid(body):return
	var feet:=body.global_position
	var view:=body.get_canvas_transform()*feet
	if not body.is_visible_in_tree() or not get_viewport_rect().grow(96).has_point(view):
		visible=false
		return
	ray.from=feet-Vector2(0,2)
	var reach:=LIT_REACH if cast_light else REACH
	ray.to=feet+Vector2(0,reach)
	var hit:=get_world_2d().direct_space_state.intersect_ray(ray)
	if hit.is_empty() or Vector2(hit.normal).y>-.9:
		visible=false
		return
	var surface:=hit.collider as CollisionObject2D
	if not surface:
		visible=false
		return
	var owner_id:=surface.shape_find_owner(hit.shape)
	var shape_node:=surface.shape_owner_get_owner(owner_id) as CollisionShape2D
	if not shape_node or not shape_node.shape is RectangleShape2D:
		visible=false
		return
	var rect: Rect2=shape_node.global_transform*shape_node.shape.get_rect()
	var height:=maxf(0,Vector2(hit.position).y-feet.y)
	var near:=clampf(1.0-height/reach,0,1)
	var center:=Vector2(roundf(feet.x),roundf(Vector2(hit.position).y))
	span=maxi(2,roundi(half_width*lerpf(.46,1.0,near)))
	# Sample only the floor top when moving up THROUGH a thin one-way platform.
	if center.y<feet.y-.6 or near<.06:
		visible=false
		return
	bounds=Vector2(ceilf(rect.position.x)-center.x,floorf(rect.end.x)-center.x)
	global_position=center
	strength=near*.70
	# If a moving deck was painted by the mechanism at z=4, print on top of it.
	z_index=5 if surface is AnimatableBody2D else 3 if surface.get_script()!=null else 2
	visible=true
	if cast_light and room_light and room_light.spatial_stage:
		silhouette.refresh(height,room_light.room_key,bounds,near)
	else:silhouette.hide()
	queue_redraw()

func row(y: int, left: int, right: int, alpha: float) -> void:
	var x0:=maxf(left,bounds.x)
	var x1:=minf(right,bounds.y)
	if x1>x0:draw_rect(Rect2(x0,y,x1-x0,1),Color(ink,alpha*strength))

func set_grade(mode: int) -> void:
	cast_light=mode==2
	if silhouette and not cast_light:silhouette.hide()
	queue_redraw()

func _draw() -> void:
	# Small cast from upper left, attached to the ACTUAL floor hit. All rows
	# share the resolved surface bounds; no painted shadow across a shaft.
	if cast_light:
		var lamp:=Vector2(INF,INF)
		if room_light and room_light.spatial_stage:lamp=room_light.room_key
		var from_left:=not lamp.is_finite() or lamp.x<=global_position.x
		var cast_span:=span*2
		if lamp.is_finite():
			cast_span+=roundi(clampf(absf(lamp.x-global_position.x)*.064,0,11))
		if from_left:
			row(0,1,cast_span,.49)
			row(1,span/2,cast_span+3,.47)
			row(2,span,cast_span+1,.31)
		else:
			row(0,-cast_span,-1,.49)
			row(1,-cast_span-3,-span/2,.47)
			row(2,-cast_span-1,-span,.31)
	row(0,-span+2,span-1,.69)
	row(1,-span,span,.94)
	row(2,-span+2,span-2,.72)
	if span>12:row(3,-span+5,span-5,.43)
