extends Node2D
## Resolve a physical receiver under the feet even when the camera or light is
## stationary: retracting platforms and moving decks can change that every tick.
const REACH:=60.
const LIT_REACH:=114.
const PoseCast:=preload("res://src/campaign/pose_cast.gd")
var sprite:Node2D
var silhouette:Node2D
var body:CharacterBody2D
var half_width:=11.
var ink:=Color("#172038")
var bounds:=Vector2.ZERO
var strength:=0.
var cast_light:=false
var room_light:RefCounted
var span:=0
var ray:=PhysicsRayQueryParameters2D.new()
var last_paint:=Vector4(INF,INF,INF,INF)
var lamp_vector:=Vector3.ZERO
var last_feet:=Vector2.INF
var last_ground:=INF
var last_revision:=-1

func setup(owner_body:CharacterBody2D,width:float,color:Color)->void:
	body=owner_body
	half_width=width
	ink=color.darkened(.46)

func _ready()->void:
	top_level=true
	z_as_relative=false
	z_index=2
	hide()
	ray.collision_mask=1
	ray.collide_with_areas=false
	ray.hit_from_inside=false
	process_physics_priority=5
	silhouette=PoseCast.new()
	silhouette.name="PoseOnReceiver"
	silhouette.source=sprite
	silhouette.contact=self
	add_child(silhouette)

func _physics_process(_dt:float)->void:
	if not is_instance_valid(body):return
	var feet:=body.global_position
	var view:=body.get_canvas_transform()*feet
	if not body.is_visible_in_tree() or not get_viewport_rect().grow(96).has_point(view):
		hide();return
	var full:bool=cast_light and room_light and room_light.spatial_stage
	var reach:=LIT_REACH if full else REACH
	ray.from=feet-Vector2(0,2)
	ray.to=feet+Vector2(0,reach)
	var hit:=get_world_2d().direct_space_state.intersect_ray(ray)
	if hit.is_empty() or Vector2(hit.normal).y>-.9:
		hide();return
	var surface:=hit.collider as CollisionObject2D
	if not surface:
		hide();return
	var owner_id:=surface.shape_find_owner(hit.shape)
	var shape_node:=surface.shape_owner_get_owner(owner_id) as CollisionShape2D
	if not shape_node or not shape_node.shape is RectangleShape2D:
		hide();return
	var rect:Rect2=shape_node.global_transform*shape_node.shape.get_rect()
	var floor_y:float=Vector2(hit.position).y
	var height:=maxf(0.,floor_y-feet.y)
	var near:=clampf(1.-height/reach,0.,1.)
	var center:=Vector2(roundf(feet.x),roundf(floor_y))
	if center.y<feet.y-.6 or near<.06:
		hide();return
	span=maxi(2,roundi(half_width*lerpf(.46,1.,near)))
	bounds=Vector2(ceilf(rect.position.x)-center.x,floorf(rect.end.x)-center.x)
	if global_position!=center:global_position=center
	strength=snappedf(near*.70,.015625)
	# If a moving deck was painted by the mechanism at z=4, print on top of it.
	z_index=5 if surface is AnimatableBody2D else 3 if surface.get_script()!=null else 2
	show()
	if full:
		var field:RefCounted=room_light.shadow_field
		var anchor:=feet.snapped(Vector2(.5,.5))
		floor_y=snappedf(floor_y,.5)
		if field.revision!=last_revision or last_feet!=anchor or last_ground!=floor_y:
			lamp_vector=field.sample(anchor,floor_y,clampf(half_width*1.75,11.,34.))
			last_feet=anchor;last_ground=floor_y;last_revision=field.revision
		silhouette.refresh(height,lamp_vector,bounds,near)
	else:silhouette.hide()
	var look:=Vector4(span,strength,maxf(bounds.x,-span),minf(bounds.y,span))
	if look!=last_paint:last_paint=look;queue_redraw()

func row(y:int,left:int,right:int,alpha:float)->void:
	var x0:=maxf(left,bounds.x)
	var x1:=minf(right,bounds.y)
	if x1>x0:draw_rect(Rect2(x0,y,x1-x0,1),Color(ink,alpha*strength))

func set_grade(mode:int)->void:
	cast_light=mode==2
	last_revision=-1
	if silhouette and not cast_light:silhouette.hide()

func _draw()->void:
	# Contact patch remains under ambient light; only the true pose cast is gated
	# by local emitters. No old synthetic directional smear, including fallback.
	row(0,-span+2,span-1,.69)
	row(1,-span,span,.94)
	row(2,-span+2,span-2,.72)
	if span>12:row(3,-span+5,span-5,.43)
