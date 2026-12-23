extends Node2D
## Actual walkable surfaces and solid mass. Never draw a bright rim at the seam
## between two collider rectangles. Both chapter textures and object silhouettes
## remain nearest-filtered at the logical 480×270 play resolution.
const DropMark := preload("res://src/ui/drop_mark.gd")
const Surface := preload("res://src/campaign/hollow_surface.gd")
var stage: Node2D
var chunk: Rect2
var rng:=RandomNumberGenerator.new()

func _ready() -> void:
	texture_filter=CanvasItem.TEXTURE_FILTER_NEAREST

func _draw() -> void:
	if stage.lighting.spatial_stage:
		_registered_edges()
		return
	var z: int=stage.zone
	var ink: Color=stage.dark
	var ledge: Color=stage.light
	rng.seed=49211+77*z+stage.room+roundi(chunk.position.x*432+chunk.position.y*14)
	# Cast a stepped underside onto the recessed wall; leave the bright playable
	# lip untouched. These marks are retained with each chunk, not re-drawn per tick.
	if stage.lighting.enabled:
		var umbra: Color=stage.lighting.ink.darkened(.52)
		for slab: Rect2 in stage.tiles:
			if slab.size.x<22 or not chunk.has_point(slab.get_center()):continue
			var width:=slab.size.x
			var lip:=slab.end.y
			var depth:=3 if slab.size.y<10 else 6
			draw_rect(Rect2(slab.position.x+2,lip,width-2,depth),Color(umbra,.51))
			draw_rect(Rect2(slab.position.x+5,lip+depth,width-7,3),Color(umbra,.26))
	if stage.lighting.enabled:
		for r: Rect2 in stage.tiles:
			if not stage.grates.has(r) and r.size.x>=24 and chunk.has_point(r.get_center()):
				_depth_cap(r,stage.lighting.grade==2)
	# First fill the merged-looking solid mass. The period is world-aligned, so a
	# huge bounding rectangle and its narrower neighbour meet with no material seam.
	for r in stage.rocks:
		if not chunk.has_point(r.get_center()):continue
		Surface.tile(self,r,z,0,Color(.73,.73,.80))
		if r.size.x>=45 and r.size.y>=50:
			for j in mini(6,int(r.get_area()/1850)):
				var px: float=r.position.x+rng.randi_range(6,int(r.size.x)-27)
				var py: float=r.position.y+rng.randi_range(10,int(r.size.y)-15)
				var vein:=ink.lerp(stage.mid,.32 if j%2 else .18)
				var d:=rng.randi_range(9,22)
				draw_polyline(PackedVector2Array([Vector2(px,py+7),Vector2(px+7,py+2),Vector2(px+d,py)]),vein,2)
	for r in stage.tiles:
		if not chunk.has_point(r.get_center()):continue
		if not stage.grates.has(r): Surface.tile(self,r,z,1)

	# Trace actual cavity boundaries; a missing graph edge can be an internal rock
	# rib even when both neighbouring entries in the occupancy grid are open.
	var g: Dictionary=stage.geometry
	var grid: Array=stage.blueprint.grid
	var cell:=Vector2(g.cell[0],g.cell[1])
	for b in g.beds:
		var col:=int(b[0])
		var row:=int(b[1])
		var p:=Vector2(cell.x*col,cell.y*row+g.origin[1])
		if not chunk.has_point(p+cell*.5):continue
		var y:=float(b[2])
		for side in [-1,1]:
			var c: int=col+side
			var opened: bool=c>=0 and c<grid[0].length() and grid[row][c]=="#"
			if opened: continue
			var xx:=p.x if side<0 else p.x+cell.x
			var loc:=xx-6 if side<0 else xx
			Surface.piece(self,Rect2(loc,p.y+1,6,maxf(2,y-p.y-1)),z,5,side<0)
			# A bevel in shadow rather than a glowing line one could mistake for a platform.
			draw_line(Vector2(xx,p.y),Vector2(xx,y-3),ink.darkened(.2),1)
			if z in [0,2,8,10,11]:
				for j in range(2,int(y-p.y)-4,19):
					draw_rect(Rect2(loc+(1 if side<0 else 2),p.y+j,3,3),ink.lerp(stage.mid,.78))
			else:
				for j in range(12,int(y-p.y)-4,23):
					var depth:=rng.randi_range(2,6)
					var at:=Vector2(xx,p.y+j)
					draw_colored_polygon(PackedVector2Array([at-Vector2(0,3),at+Vector2(side*depth,2),at+Vector2(0,5)]),ink.lerp(stage.mid,.54))
		if row==0 or grid[row-1][col]==".":
			# Downward-facing caps are shaded and have inward notches, not walk lines.
			Surface.tile(self,Rect2(p.x,p.y-4,cell.x,5),z,1,Color(.84,.84,.9),Vector2i(0,-floori(p.y)))
			for j in range(12,int(cell.x)-8,17):
				var d:=rng.randi_range(3,8)
				var v:=p+Vector2(j,0)
				if z in [0,2,8,10,11]:
					draw_rect(Rect2(v-Vector2(3,2),Vector2(7,4+d/2)),ink.lerp(stage.mid,.42))
				else:
					draw_colored_polygon(PackedVector2Array([v-Vector2(5,2),v+Vector2(6,-2),v+Vector2(2,d)]),ink.lerp(stage.mid,.50))
	for r in stage.rocks:
		if not chunk.has_point(r.get_center()):continue
		# Thin walls may separate two excavated cells despite both having the same row.
		if r.size.x>=13 and r.size.x<=18 and r.size.y>44:
			Surface.piece(self,Rect2(r.position,Vector2(4,r.size.y)),z,5)
			Surface.piece(self,Rect2(r.end.x-4,r.position.y,4,r.size.y),z,5,true)
	for r in stage.tiles:
		if not chunk.has_point(r.get_center()):continue
		if not stage.grates.has(r):
			Surface.piece(self,Rect2(r.position,Vector2(r.size.x,minf(6,r.size.y))),z,4)
			draw_line(Vector2(r.position.x+1,r.end.y-1),Vector2(r.end.x-1,r.end.y-1),ink.darkened(.36),1)
			_trim(r,z)
		else:
			Surface.piece(self,Rect2(r.position,Vector2(r.size.x,mini(6,int(r.size.y)))),z,7)
			# Platforms use hollow ends and recessed piers; the glow is smaller
			# than the gold exit labels. A blue notch indicates a drop-through lip.
			for side in [-1,1]:
				var x: float=r.position.x+2 if side<0 else r.end.x-5
				draw_rect(Rect2(x,r.position.y+2,3,4),ink.darkened(.38))
				draw_rect(Rect2(x,r.position.y,3,1),ledge.lerp(Color.WHITE,.19))
			DropMark.draw_on(self,Vector2(r.get_center().x,r.end.y),ledge)

func _registered_edges() -> void:
	# Bright at the true floor plane only. Never promote a 3D trim / support
	# to a collision edge; blue/copper drop notches retain the same 2D pixels.
	for r: Rect2 in stage.tiles:
		if not chunk.has_point(r.get_center()):continue
		var a:=r.position
		var b:=Vector2(r.end.x,a.y)
		var grate: bool=stage.grates.has(r)
		var edge: Color=stage.mid.lerp(stage.light,.76 if grate else .59)
		draw_line(a,b,edge,1)
		if grate:
			draw_rect(Rect2(a+Vector2(2,1),Vector2(4,2)),edge)
			draw_rect(Rect2(b+Vector2(-6,1),Vector2(4,2)),edge)
			DropMark.draw_on(self,Vector2(r.get_center().x,r.end.y),stage.light)
		elif r.size.x>24:
			draw_line(a+Vector2(0,2),b+Vector2(0,2),Color(stage.dark,.57),1)

## The only high-contrast lip is the actual collision Y. Each cap recedes INTO
## the set, away from the viewer; no extruded false platform on one-way grates.
func _depth_cap(r: Rect2,full: bool) -> void:
	var a:=r.position
	var b:=Vector2(r.end.x,a.y)
	var back:=Vector2(8,-7) if full else Vector2(4,-4)
	var tint: Color=stage.mid.lerp(stage.light,.38)
	draw_colored_polygon([a,b,b+back,a+back],stage.dark.lerp(tint,.65))
	draw_colored_polygon([b,b+back,b+back+Vector2(0,minf(7,r.size.y)),b+Vector2(0,minf(7,r.size.y))],stage.dark.darkened(.21))
	if full:
		var phase:=fposmod(32.0-fposmod(a.x,32.0),32.0)
		for i in range(ceili(phase),floori(r.size.x)-1,32):
			draw_line(a+Vector2(i,0),a+Vector2(i,0)+back,Color(stage.dark,.53),1)
		draw_line(a+back,b+back,Color(tint,.30),1)

func _trim(r: Rect2,z: int) -> void:
	var v:=r.position
	var gap: int=[31,26,42,28,31,40,24,34,39,25,44,36][z]
	var x:=fposmod(r.position.x*31+stage.room*7,10.0)+10
	var m: Color=stage.mid.lerp(stage.light,.29)
	while x<r.size.x-6:
		var p:=Vector2(roundf(v.x+x),v.y)
		match z:
			0,8:
				draw_rect(Rect2(p+Vector2(-2,7),Vector2(5,3)),m)
				draw_rect(Rect2(p+Vector2(-1,7),Vector2(3,1)),m.lightened(.19))
			1,6:
				var h:=rng.randi_range(2,5)
				draw_line(p,p-Vector2(3,h),m,1)
				draw_line(p,p+Vector2(2,-h-1),m.lightened(.11),1)
				if z==6:draw_rect(Rect2(p+Vector2(1,-h-1),Vector2(2,2)),m)
			2,4,10:
				draw_rect(Rect2(p+Vector2(-3,6),Vector2(7,6)),stage.dark)
				draw_rect(Rect2(p+Vector2(-2,7),Vector2(5,4)),m)
				draw_rect(Rect2(p+Vector2(-1,8),Vector2(3,2)),stage.dark)
			3,9:
				draw_colored_polygon(PackedVector2Array([p-Vector2(3,0),p+Vector2(1,-4),p+Vector2(3,0)]),m)
			5,7:
				draw_line(p+Vector2(-5,8),p+Vector2(4,8),m,1)
			11:
				draw_line(p+Vector2(-3,5),p+Vector2(-1,10),m,1)
				draw_line(p+Vector2(2,5),p+Vector2(0,10),m,1)
		x+=gap
