extends Node2D
## Bloodmoon side area: nearest-filtered architectural plates, independently
## parallaxed, plus retained world-space stonework on the actual collision tops.
## No editor baking, third-party textures, particles or per-tile nodes at runtime.
const NAMES := ["gate","nave","belfry","cistern","vestry","archives","windbridge","glazier","quay","mirrors","observatory","forge","ashaltar","moonlift","forecourt"]
var reusable_stone:Texture2D
const CHAPEL := "res://art/crimson_chapel/boss/chapel.png"
const BASE := "res://art/bloodmoon/set/"
const SEAM := Color("#181622")
const EDGE := Color("#bb8483")
var room_id: int = 0
var bounds := Rect2(0,0,760,270)
var platforms: Array = []
var plates: Array[Sprite2D] = []
var motions: Array[Vector2] = []
var lamps: Array[Vector2] = []
var clock := 0.0
var before := Vector2.INF

class Surfaces extends Node2D:
	var host: Node2D
	func _draw() -> void:
		host.draw_surface_on(self)

class Air extends Node2D:
	var host: Node2D
	func _draw() -> void:
		host.draw_air_on(self)

var air: Air
var cathedral_ready := false
func _ready() -> void:
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	var chapel_tex:Texture2D
	reusable_stone=preload("res://src/crimson_chapel/chapel_art.gd").texture("chapel")
	if room_id == 15: chapel_tex=reusable_stone
	if room_id == 15 and chapel_tex != null:
		cathedral_ready = true
		var backdrop := Sprite2D.new()
		backdrop.centered = false
		backdrop.texture = chapel_tex
		backdrop.scale = Vector2(480.0,270.0) / backdrop.texture.get_size()
		backdrop.position = Vector2(bounds.position.x,0)
		backdrop.z_index = -15
		add_child(backdrop)
	else:
		var key: String = NAMES[clampi(room_id,0,NAMES.size()-1)]
		plate(key+"_sky",Vector2(.74,.62),-19)
		plate(key+"_rear",Vector2(.39,.28),-18)
		plate(key+"_stone",Vector2(.13,.11),-17)
	var surfaces := Surfaces.new()
	surfaces.host = self
	surfaces.z_index = -3
	add_child(surfaces)
	# Candle flames and dust are a tiny, independent retained layer.
	# Never redraw the expensive slabs just to move a mote.
	air = Air.new()
	air.host = self
	air.z_index = -4
	add_child(air)
	for q in [[137,197],[313,185],[543,202],[733,190]]:
		lamps.append(Vector2(q[0],q[1]))
	if room_id == 15: lamps.clear()
func plate(key: String, drift: Vector2, depth: int) -> void:
	var resource := BASE + key + ".png"
	var tex:Texture2D
	if ResourceLoader.exists(resource): tex=load(resource)
	elif FileAccess.file_exists(resource):
		var image:=Image.load_from_file(resource)
		if image and not image.is_empty():tex=ImageTexture.create_from_image(image)
	if not tex: push_error("Missing bloodmoon set: "+resource); return
	var p := Sprite2D.new()
	p.centered = false
	p.texture = tex
	p.z_index = depth
	add_child(p)
	plates.append(p)
	motions.append(drift)
func _process(delta: float) -> void:
	clock += delta
	var camera := get_viewport().get_camera_2d()
	if camera != null and not plates.is_empty():
		var half := get_viewport_rect().size * .5 / camera.zoom
		var corner := (to_local(camera.get_screen_center_position()) - half).round()
		if corner != before:
			for i in plates.size():
				# Keep plates anchored to map edges during camera shake/transition;
				# no texture tiling and no soft interpolation on a pixel grid.
				var delta_cam := Vector2(clampf(corner.x,0,maxf(0,bounds.size.x-480)),clampf(corner.y,-140,120))
				plates[i].position = (delta_cam*motions[i]).round()
			before = corner
	if int(clock*9.0) != int((clock-delta)*9.0) and is_instance_valid(air): air.queue_redraw()
func tone(base: Color, tint: Color, x: int, y: int, amt: float) -> Color:
	var h := ((x*7919) ^ (y*982451) ^ ((room_id+17)*191)) & 255
	return base.lerp(tint,amt*float(h)/255.0)
func draw_surface_on(c: CanvasItem) -> void:
	# The approved boss painting already includes the collision lip and masonry.
	if cathedral_ready: return
	var rock := Color("#322a3a") if room_id != 3 else Color("#27313b")
	var granite := Color("#70606a") if room_id != 3 else Color("#566970")
	var rim := EDGE if room_id != 3 else Color("#9a9a9d")
	for obj in platforms:
		if not obj is Rect2: continue
		var r:Rect2 = obj
		if r.size.x<=0 or r.size.y<=0: continue
		var x0:=int(r.position.x);var y0:=int(r.position.y)
		var w:=int(r.size.x);var h:=int(r.size.y)
		# Exclude tall, narrow invisible edge guards – no fake wall at the screen edge.
		if w<=7 and h>=45:continue
		var base:=rock
		if h<=12: base=Color("#403044") if room_id!=2 else Color("#4a353d")
		c.draw_rect(r,base)
		# Offset masonry courses: bleeding the last row past the actual bottom would
		# misrepresent a traversable opening below a shelf.
		var row:=0
		for y in range(y0+4,y0+h,8):
			var u: int = x0-(12 if row%2 else 0)
			while u<x0+w:
				var bw:=21+absi((u*73+y*7)%8)
				var left:=maxi(x0,u);var right:=mini(x0+w,u+bw-1)
				var bh:=mini(7,y0+h-y)
				if right>left:
					c.draw_rect(Rect2(left,y,right-left,maxi(1,bh)),tone(base,granite,u,y,.30))
					c.draw_rect(Rect2(left,y,right-left,1),tone(base,granite,u,y,.55))
					if y+3<y0+h and right-left>9:
						c.draw_rect(Rect2(left+3,y+2,3+absi(u%4),1),tone(base,granite,u+31,y,.45))
				u+=bw
			row+=1
		# Reuse the approved chapel's carved stone grain, not its full background.
		if reusable_stone and h>=5:
			var xx:=x0
			while xx<x0+w:
				var sw:=mini(64,x0+w-xx)
				var yy:=y0+4
				while yy<y0+h:
					var sh:=mini(22,y0+h-yy)
					var sample_x:=absi((xx*31+row+room_id*17)%395)
					var sample_y:=225+absi((yy*13+room_id)%18)
					c.draw_texture_rect_region(reusable_stone,Rect2(xx,yy,sw,sh),Rect2(sample_x,sample_y,sw,sh),Color(.90,.95,1.,.55))
					yy+=sh
				xx+=sw
		if h<=19 and w>=35:
			# Stone corbels, suspended stairs or trussed galleries; these are scenery
			# only and rendered deep/shadowed, while the bright collision lip is exact.
			var oak:=Color("#3b3039");var cut:=Color("#66505a")
			for dx in [7,w-13]:
				var xx:=x0+float(dx)
				if room_id in [2,6,8,13]:
					c.draw_line(Vector2(xx,y0+h),Vector2(xx+6,y0+h+8),oak,2)
					c.draw_line(Vector2(xx+6,y0+h+8),Vector2(xx+13,y0+h),cut,1)
				else:
					c.draw_rect(Rect2(xx-1,y0+h,8,2),cut)
					c.draw_rect(Rect2(xx+1,y0+h+2,5,2),oak)
					c.draw_rect(Rect2(xx+2,y0+h+4,3,2),oak)
		# Bright squared lips are the walkable surfaces. Backdrop arches never use them.
		c.draw_rect(Rect2(x0,y0,w,1),rim)
		c.draw_rect(Rect2(x0,y0+1,w,mini(2,maxi(0,h-1))),granite)
		for x in range(x0+4,x0+w-2,11):
			var width:=mini(x0+w-x,2+absi((x*3+y0)%6))
			c.draw_rect(Rect2(x,y0,width,1),tone(rim,Color("#f2d6b4"),x,y0,.4))
			if h>=4: c.draw_rect(Rect2(x+1,y0+2,1,2),SEAM)
		if h>7 and h<=19:
			c.draw_rect(Rect2(x0,y0+h-2,w,2),SEAM)
func draw_air_on(c:CanvasItem) -> void:
	if room_id==15:return
	# Background highlights are muted and organic; only combat owns solid scarlet.
	var t:=floorf(clock*9)/9
	for k in 14:
		var x:=fposmod(k*89.1+t*(1.5+k%3),bounds.size.x)
		var y:=58+fposmod(k*37.-t*(2.+k%3),156.)
		c.draw_rect(Rect2(roundf(x),roundf(y),1,1),Color(.78,.62,.58,.16+.12*(1.+sin(t+k))*.5))
	if room_id==3:
		for k in 22:
			var px:=fposmod(k*43+t*2.,bounds.size.x-4)
			c.draw_rect(Rect2(roundf(px),214+k%7,2+k%4,1),Color(.62,.67,.71,.22))