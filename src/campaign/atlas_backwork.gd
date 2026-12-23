extends Node2D
## World-space back wall, recesses and middle architecture, independent of far sky.
const Surface := preload("res://src/campaign/hollow_surface.gd")
const Structures := preload("res://src/campaign/hollow_structures.gd")
var stage: Node2D
var chunk: Rect2
var kit: int
var geometry: Dictionary
var grid: Array
var cell: Vector2
var ink: Color
var seam: Color
var outline: Color

func _ready() -> void:
	texture_filter=CanvasItem.TEXTURE_FILTER_NEAREST
	kit=stage.zone
	geometry=stage.geometry
	grid=stage.blueprint.grid
	cell=Vector2(geometry.cell[0],geometry.cell[1])
	ink=stage.dark.darkened(.25)
	seam=stage.dark.lerp(stage.mid,.51)
	outline=stage.dark.lerp(stage.mid,.86)

func _open(x: int,y: int) -> bool:
	return y>=0 and y<grid.size() and x>=0 and x<grid[y].length() and grid[y][x]=="#"

func _wall(area: Rect2, swatch: int, detail := Color.WHITE) -> void:
	Surface.tile(self,area,kit,swatch,detail)

func _open_air(x: int,y: int,maxrow: int) -> bool:
	# Either an authored vertical exterior (wind, petals, ice) or a few outer
	# walls with sight lines beyond the excavation. Deep wells are deliberately blind.
	if y==maxrow or y>=grid.size()-2: return false
	if y<=2 and x>=grid[0].length()-2 and kit in [0,3,6,7,10,11]:return true
	if y==0 and kit in [0,1,3,4,7,9,10,11]:return true
	if y<=1 and kit in [0,7] and x>=4:return true
	return false

func _draw() -> void:
	if stage.lighting.spatial_stage:return
	var st:=Structures.new()
	var shafts: Array=geometry.shafts
	var posts=stage.blueprint.stations
	var atrium: Dictionary=geometry.get("atrium",{})
	var split := {}
	for e in geometry.edges:
		var a: Array=e[0]
		var b: Array=e[1]
		if a[1]==b[1]:split[Vector2i(a[0],a[1])]=true
	for b in geometry.beds:
		var x:=int(b[0])
		var y:=int(b[1])
		var left:=x*cell.x
		var top: float=y*cell.y+geometry.origin[1]
		if not chunk.has_point(Vector2(left,top)+cell*.5):continue
		var bottom:=float(b[2])
		var true_area:=Rect2(left,top-1,cell.x,bottom-top+3)
		var bay:=true_area.grow(-9)
		var air:=_open_air(x,y,grid.size()-1)
		var aperture: bool=not air and (x*7+y*3+stage.room*5+kit)%5 in [1,2] and not shafts.has([x,y])
		var fade:=clampf(0.93-.22*float(y)/maxf(1.0,grid.size()-1.0),.62,1.0)
		var phase: int=(x+y*3+kit+stage.room)%5
		if not air and not aperture:
			_wall(true_area,2,Color(fade*.86,fade*.91,fade))
		elif aperture:
			# An opening cut out from the back wall, with an actual stepped arch.
			# Different region families use different header proportions.
			var q:=roundf(cell.x*(.17 if kit%3==0 else .24))
			var h:=13 if kit in [0,2,4,8,10,11] else 6
			var header:=roundf(true_area.size.y*.19)
			var sill:=bottom-h-8
			var tint:=Color(fade*.84,fade*.91,fade)
			_wall(Rect2(left,top-1,q,sill-top+1),3,tint)
			_wall(Rect2(left+cell.x-q,top-1,q,sill-top+1),3,tint)
			_wall(Rect2(left+q,top-1,cell.x-2*q,header),3,tint)
			_wall(Rect2(left+q,top+header-1,q*.38,8),3,tint)
			_wall(Rect2(left+cell.x-q*1.38,top+header-1,q*.38,8),3,tint)
			_wall(Rect2(left,sill,cell.x,bottom-sill+2),3,tint)
			var root:=Vector2(left+q,top+header+8)
			var midx:=left+cell.x*.5
			var right:=Vector2(left+cell.x-q,root.y)
			# A little reflected light grazes the inside of the actual opening.
			# Uprights/mullions are painted over it; nothing crosses the playable lip.
			if stage.lighting.enabled:
				st.configure(self,ink,seam,outline)
				var hit: Color=stage.light.lerp(Color.WHITE,.36)
				var y1:=root.y+4
				var y2:=minf(sill-3,y1+39)
				var strip:=minf(14,(right.x-root.x)*.18)
				if y2>y1+10:
					var bold: bool=stage.lighting.grade==stage.lighting.ATMOSPHERE
					if bold:
						# Diffuse tapered light volume and a short bright aperture, both
						# bound to the world. No screen-space fog or artificial camera halo.
						var shaft:=Color(stage.lighting.profile[4])
						var x0:=root.x+6
						var x1:=minf(right.x-5,x0+strip+11)
						var end_shift:=minf(24,(right.x-root.x)*.29)
						st.fill([Vector2(x0,y1),Vector2(x1,y1),Vector2(minf(right.x-2,x1+end_shift),y2),Vector2(x0+end_shift*.65,y2)],Color(shaft,.136))
						st.fill([Vector2(x0+3,y1),Vector2(x0+8,y1),Vector2(x0+end_shift,y2),Vector2(x0+end_shift*.7,y2)],Color(shaft,.119))
						st.rect(x0,y1-1,maxf(3,strip*.63),2,Color(shaft,.79))
					st.fill([Vector2(root.x+3,y1),Vector2(root.x+3+strip,y1),Vector2(root.x+strip+21,y2),Vector2(root.x+17,y2)],Color(hit,.080))
					st.rect(root.x+1,root.y+3,2,sill-root.y-4,Color(hit,.22))
					st.rect(root.x+3,sill-2,right.x-root.x-5,1,Color(hit,.30))
			st.configure(self,ink,seam,outline)
			st.chain([Vector2(root.x,sill),root,root+Vector2(q*.38,-8),right-Vector2(q*.38,8),right,Vector2(right.x,sill)],ink.darkened(.15),9)
			st.chain([Vector2(root.x-1,sill),root-Vector2(1,0),root+Vector2(q*.38,-9),right-Vector2(q*.38,9),right+Vector2(1,0),Vector2(right.x+1,sill)],outline,1)
			draw_rect(Rect2(left+q-4,sill-1,cell.x-2*q+8,4),seam)
			if kit in [4,8,10,11]:
				draw_line(Vector2(midx,root.y-9),Vector2(midx,sill-3),ink,3)
			elif kit in [2,5]:
				draw_line(Vector2(root.x,sill-17),Vector2(right.x,sill-17),ink,3)
		elif kit in [0,3,7,9]:
			# The open side has silhouette fragments, not the complete opaque wall.
			draw_rect(Rect2(left,top,8,true_area.size.y-3),ink)
			draw_rect(Rect2(left+8,top,2,true_area.size.y-3),seam)

		if not split.has(Vector2i(x,y)) and _open(x+1,y):
			draw_rect(Rect2(left+cell.x-8,top,7,bottom-top),ink)
		if not air:
			# Occlusion bands are bled into recesses so neighboring rectangles do not
			# read as a wall of identical framed tiles.
			if not _open(x,y-1):
				for j in 4:draw_rect(Rect2(left,top+j*4,cell.x,4),Color(ink,.40-j*.075))
			if not _open(x,y+1):
				for j in 4:draw_rect(Rect2(left,bottom-4-j*4,cell.x,4),Color(ink,.58-j*.10))
		if air or ((not aperture) and (phase==3 or phase==0)) or (not atrium.is_empty() and atrium.top==[x,y]):
			var g:=outline.lerp(stage.light,.11 if air else .045)
			st.configure(self,ink if not air else stage.dark.lerp(seam,.42),seam,g)
			st.bay(bay,kit,phase+x%2+(0 if y<=2 else 1),air or aperture)
			# Long atria get a second, offset span with a recess at the foot of
			# the short balcony; it makes the two storeys read as one chamber.
			if not atrium.is_empty() and atrium.top==[x,y]:
				st.rect(left+cell.x*.14,top+44,4,bottom-top+cell.y*.51,ink)
				st.rect(left+cell.x*.82,top+44,4,bottom-top+cell.y*.51,seam)

	# Shafts have fixed side supports and flecks of lime/lights. No supports get drawn
	# across the true lip, where the player needs to see whether it's a one-way.
	for c in shafts:
		var x: float=(c[0]+.5)*cell.x
		var y: float=geometry.origin[1]+(c[1]+1)*cell.y
		if not chunk.has_point(Vector2(x,y-cell.y*.5)):continue
		var width: float=minf(cell.x*.27,40)
		for side in [-1,1]:
			var a:=Vector2(x+side*width,y-31)
			draw_line(a,a+Vector2(0,cell.y+34),ink,5)
			draw_line(a+Vector2(side,0),a+Vector2(side,cell.y+30),seam,1)
			for j in 5:
				var p:=a+Vector2(0,j*(cell.y+20)*.21)
				var q:=p+Vector2(side*6,7)
				draw_line(p,q,seam,2)
				if j==1:draw_rect(Rect2(q.x,q.y,2,2),outline.lerp(stage.light,.28))
	# A hand-set major landmark behind the mechanism's placement in each room.
	var p:=Vector2(posts[0][0],posts[0][1])
	if not chunk.has_point(p-Vector2(0,45)):return
	var left:=clampf(p.x-50,1,geometry.width-102)
	st.configure(self,ink,seam.lerp(outline,.37),outline.lerp(stage.light,.24))
	st.bay(Rect2(left,p.y-125,100,112),kit,0,false)
