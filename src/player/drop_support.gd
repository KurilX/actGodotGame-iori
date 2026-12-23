extends RefCounted
## Inspect the collision that actually supports the character, not art dimensions,
## a level-builder tag, or a downward ray through the player to some other shelf.
var ready := false
var _supports: Array[PhysicsBody2D] = []
var _ignored := {} # body instance id -> weak body
var _foot := RectangleShape2D.new()
var _query := PhysicsShapeQueryParameters2D.new()

func _init() -> void:
	_query.shape = _foot
	_query.collide_with_areas = false

func _one_way_shape(body: PhysicsBody2D, index: int) -> CollisionShape2D:
	if body == null or index < 0: return null
	var owner := body.shape_find_owner(index)
	var node := body.shape_owner_get_owner(owner) as CollisionShape2D
	if node == null or node.disabled or not node.one_way_collision: return null
	# An exception applies to an entire body. Never ignore a compound body
	# (a wall and one-way shelf might have the same owner in a future map).
	if body.get_shape_owners().size() != 1 or body.shape_owner_get_shape_count(owner) != 1: return null
	if not node.shape is RectangleShape2D: return null
	return node

func sample(p: CharacterBody2D) -> void:
	ready = false
	_supports.clear()
	if not p.is_on_floor(): return
	var on_grate := false
	for i in p.get_slide_collision_count():
		var hit := p.get_slide_collision(i)
		if hit.get_normal().dot(p.up_direction) < cos(p.floor_max_angle): continue
		if _one_way_shape(hit.get_collider() as PhysicsBody2D,hit.get_collider_shape_index()) == null: return
		on_grate = true
	if not on_grate: return
	# Godot may report only the first floor at a coplanar join. Check the entire
	# sole for a second supporting body (a solid stone lip or adjacent grate).
	var sole := p.get_node("CollisionShape2D") as CollisionShape2D
	var size := (sole.shape as RectangleShape2D).size
	var feet := sole.to_global(Vector2(0,size.y * .5))
	_foot.size = Vector2(size.x - .06,1.0)
	_query.transform = Transform2D(0,feet + Vector2.DOWN * .48)
	_query.collision_mask = p.collision_mask
	var exclude: Array[RID] = [p.get_rid()]
	for body in p.get_collision_exceptions():
		if is_instance_valid(body): exclude.append(body.get_rid())
	_query.exclude = exclude
	var hits := p.get_world_2d().direct_space_state.intersect_shape(_query,16)
	if hits.size() >= 16: return
	for match_data in hits:
		var b := match_data.collider as PhysicsBody2D
		if _one_way_shape(b,match_data.shape) == null:
			_supports.clear()
			return
		if not _supports.has(b): _supports.append(b)
	if _supports.is_empty(): return
	# Docked lifts can rest immediately over solid ground. Their physical deck
	# is still one-way, but the HUD must not promise a passage into that floor.
	_foot.size = Vector2(size.x - .06,8)
	_query.transform = Transform2D(0,feet + Vector2.DOWN * 4)
	for support in _supports: exclude.append(support.get_rid())
	_query.exclude = exclude
	var below := p.get_world_2d().direct_space_state.intersect_shape(_query,16)
	if below.size() >= 16: return
	for item in below:
		if _one_way_shape(item.collider as PhysicsBody2D,item.shape) == null: return
	ready = true

# Only consulted for a pending down+jump while descending. A jump buffered just
# above a grate should not turn into a coyote jump before the next contact.
func approaching(p: CharacterBody2D, distance: float) -> bool:
	var hit := KinematicCollision2D.new()
	if not p.test_move(p.global_transform,Vector2.DOWN * distance,hit): return false
	return hit.get_normal().dot(p.up_direction) >= cos(p.floor_max_angle) and _one_way_shape(hit.get_collider() as PhysicsBody2D,hit.get_collider_shape_index()) != null

func begin(p: CharacterBody2D) -> bool:
	if not ready: return false
	for body in _supports:
		if not is_instance_valid(body) or body.is_queued_for_deletion(): return false
	for body in _supports:
		p.add_collision_exception_with(body)
		_ignored[body.get_instance_id()] = weakref(body)
	ready = false
	_supports.clear()
	return true

func maintain(p: CharacterBody2D) -> void:
	# Restore specific shelves once the feet have crossed their underside; the
	# next rung remains collidable even when its spacing is less than body height.
	for id in _ignored.keys():
		var body: PhysicsBody2D = _ignored[id].get_ref()
		if not is_instance_valid(body):
			_ignored.erase(id)
			continue
		var node := _one_way_shape(body,0)
		var release := node == null or not (body.collision_layer & p.collision_mask)
		if not release:
			var where := node.to_local(p.global_position)
			var half: Vector2 = node.shape.size * .5
			release = where.y > half.y + 2 or where.y < -half.y - 2 or absf(where.x)>half.x+12
		if release:
			p.remove_collision_exception_with(body)
			_ignored.erase(id)
