extends RefCounted
## Drives the real player. The harness may set up a room once, but never moves the
## transform between waypoints. A parcel of key inputs must reach every landing.
static func release() -> void:
	for k in ["move_left","move_right","jump","ui_down"]: Input.action_release(k)
static func at(s,c: Array) -> Vector2:
	var xx: float=(c[0]+.5)*s.geometry.cell[0]
	for b in s.geometry.beds:
		if int(b[0])==int(c[0]) and int(b[1])==int(c[1]): return Vector2(xx,b[2])
	return Vector2.INF
static func walk(s,where: Vector2,vertical := false) -> bool:
	var p: CharacterBody2D=s.player
	var tree: SceneTree=s.get_tree()
	var can_press := true
	var since := 20
	var tick := 0
	var max_ticks := 620 if vertical else maxi(350,ceili(absf(where.x-p.position.x)*2.4))
	while tick<max_ticks:
		var dx:=where.x-p.position.x
		var dy:=where.y-p.position.y
		var floor_now:=p.is_on_floor()
		if absf(dx)<5 and absf(dy)<3 and floor_now:
			release(); return true
		if dx>2.8: Input.action_press("move_right")
		else: Input.action_release("move_right")
		if dx< -2.8: Input.action_press("move_left")
		else: Input.action_release("move_left")
		if floor_now and can_press and ((vertical and absf(dx)<10 and absf(dy)>3) or (not vertical and p.is_on_wall() and absf(dx)>5) or (absf(dx)<7 and dy>8)):
			if dy>3 and (vertical or absf(dx)<7): Input.action_press("ui_down")
			else: Input.action_release("ui_down")
			Input.action_press("jump")
			can_press=false
			since=0
		elif since>=7 and p.velocity.y>=0:
			Input.action_release("jump")
			Input.action_release("ui_down")
			can_press=true
		since+=1
		tick+=1
		await tree.physics_frame
	release()
	print("PROBE STUCK z/r ",s.zone,"/",s.room," target ",where," actor ",p.position," floor ",p.is_on_floor()," wall ",p.is_on_wall())
	return false
static func route(s,cells: Array) -> bool:
	var prev: Array=cells[0]
	for c in cells:
		var v: bool=int(prev[1])!=int(c[1])
		if not await walk(s,at(s,c),v):return false
		prev=c
	return true
