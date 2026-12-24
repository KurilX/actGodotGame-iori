extends Node
## A 480×270 render-only village set. Paths, actors and gates remain on z=0.
## Unlike the flat village fallback, scene silhouettes and occlusion come from
## building volumes, covered walkways, beams and a true sloping street deck.
const Batch:=preload("res://src/campaign/depth_mesh.gd")
const Surface:=preload("res://shaders/room_depth.gdshader")
const SIZE:=Vector2i(480,270)
const EYE:=266.
const VANISH:=135.
const COLORS:=[
	[["334e6b","54728a","c9edf1","182540"],["302949","4c5777","a5bad4","181b37"],["554751","896d69","f5c283","211c34"]],
	[["26494c","487077","b5ebbd","172e3a"],["413654","755b74","c9bcd7","251b3c"],["48463f","877558","e7ce85","182630"]]
]
var studio: SubViewport
var eye: Camera3D
var rig: Node3D
var zone:=-1
var position_x:=INF
var last_source:=Vector2.INF
var mats: Array[ShaderMaterial]=[]
var fixtures: Array[Vector2]=[]
var triangles:=0

func prepare(village: Dictionary) -> void:
	if DisplayServer.get_name()=="headless" or "--flat-village" in OS.get_cmdline_user_args(): return
	var area:=int(village.zone)
	if studio and zone==area: return
	close_set()
	zone=area
	studio=SubViewport.new()
	studio.name="VillageStageRender"
	studio.size=SIZE
	studio.own_world_3d=true
	studio.transparent_bg=true
	studio.msaa_3d=Viewport.MSAA_DISABLED
	studio.positional_shadow_atlas_size=0
	studio.render_target_update_mode=SubViewport.UPDATE_DISABLED
	studio.gui_disable_input=true
	studio.physics_object_picking=false
	add_child(studio)
	rig=Node3D.new()
	studio.add_child(rig)
	eye=Camera3D.new()
	eye.set_perspective(rad_to_deg(2.*atan(float(SIZE.y)/2./EYE)),16.,1000.)
	eye.keep_aspect=Camera3D.KEEP_HEIGHT
	rig.add_child(eye)
	eye.current=true
	build(village.ground)
	refresh(0.,Vector2.INF)

func close_set() -> void:
	if studio:studio.render_target_update_mode=SubViewport.UPDATE_DISABLED;studio.queue_free()
	studio=null;eye=null;rig=null
	position_x=INF;last_source=Vector2.INF
	fixtures.clear();mats.clear()
	triangles=0

func refresh(camera:float, source:Vector2) -> void:
	if not studio: return
	if camera==position_x and source==last_source:return
	position_x=camera;last_source=source
	eye.position=Vector3(camera+SIZE.x*.5,-VANISH,EYE)
	for mat:ShaderMaterial in mats:mat.set_shader_parameter("room_key_xy",source if source.is_finite() else Vector2(-999999,0))
	studio.render_target_update_mode=SubViewport.UPDATE_ONCE

func surface_layer(c:CanvasItem) -> void:
	if studio:c.draw_texture_rect(studio.get_texture(),Rect2(Vector2.ZERO,Vector2(SIZE)),false,Color(.78,.83,.91) if zone==0 else Color(.75,.84,.84))

func surface(i:int) -> ShaderMaterial:
	var tones:Array=COLORS[zone][i]
	var mat:=ShaderMaterial.new()
	mat.shader=Surface
	for entry in [["base_color",tones[0]],["stone_color",tones[1]],["rim_color",tones[2]],["deep_color",tones[3]],["key_color","a1b6cb" if zone==0 else "7eb6a7"],["fill_color","566aa0" if zone==0 else "487b90"]]:
		mat.set_shader_parameter(entry[0],Color(entry[1]))
	mat.set_shader_parameter("chapter",zone)
	mat.set_shader_parameter("family",0 if i==0 else 3 if i==1 else 2)
	mats.append(mat)
	return mat

static func v(x:float,y:float,z:float)->Vector3:
	return Vector3(x,-y,z)

static func ground(profile:Array,x:float)->float:
	for i in range(1,profile.size()):
		if x<=float(profile[i][0]):return lerpf(float(profile[i-1][1]),float(profile[i][1]),clampf(inverse_lerp(float(profile[i-1][0]),float(profile[i][0]),x),0.,1.))
	return float(profile[-1][1])

static func block(m:RefCounted,x:float,y:float,w:float,h:float,front:float,rear:float,col:Color)->void:
	m.volume(Rect2(x,y,w,h),front,rear,col)

static func roof(m:RefCounted,x:float,y:float,w:float,front:float,back:float,h:float,tag:Color)->void:
	var a:=v(x,y,front);var b:=v(x+w,y,front);var c:=v(x+w*.47,y-h,front)
	var aa:=v(x,y,back);var bb:=v(x+w,y,back);var cc:=v(x+w*.47,y-h,back)
	m.face(a,c,cc,aa,Vector3(-.62,.78,0),tag)
	m.face(c,b,bb,cc,Vector3(.62,.78,0),tag.darkened(.16))
	m.face(a,b,c,c,Vector3.BACK,tag.darkened(.24))
	# Tiny stepped bands read as tile rows / laminated planks, not a flat roof wedge.
	for k in 5:
		var t:=float(k+1)/6.
		var y0:=y-(h*t)
		var lx:=x+(w*.47*t)
		var rx:=x+w-w*.53*t
		block(m,lx,y0-.8,rx-lx,1.25,front+2.,front-2.,tag.lightened(.176 if k%2==0 else .082))

static func column(m:RefCounted,x:float,y:float,h:float,z:float,w:float,col:Color)->void:
	block(m,x-w/2.,y-h,w,h,z,z-20,col)
	for k in [0.,h*.26,h-5,h-2]:block(m,x-w*.65,y-h+k,w*1.3,2,z+1.5,z-21,col.lightened(.18))

func deck(m:RefCounted,profile:Array)->void:
	for i in range(1,profile.size()):
		var a:Array=profile[i-1];var b:Array=profile[i]
		var x0:=float(a[0]);var x1:=float(b[0]);var y0:=float(a[1]);var y1:=float(b[1])
		var tag:=Color(.50,.29,.62) if zone==0 else Color(.48,.27,.54)
		var top_normal:=Vector3((y1-y0)/(x1-x0),1.,0).normalized()
		m.face(v(x0,y0,-53),v(x1,y1,-53),v(x1,y1,.05),v(x0,y0,.05),top_normal,tag.lightened(.15))
		m.face(v(x0,y0,0),v(x1,y1,0),v(x1,238,0),v(x0,238,0),Vector3.BACK,tag.darkened(.16))
		m.face(v(x0,y0,0.15),v(x1,y1,.15),v(x1,y1+3.,.15),v(x0,y0+3.,.15),Vector3.BACK,tag.lightened(.38))
	for x in range(8,713,17 if zone==1 else 31):
		var y:=ground(profile,x)
		block(m,x,y+5,2,14,.26,-2,Color(.30,.18,.35))
		if zone==1:block(m,x-3,y-.3,6,.7,-5,-52,Color(.48,.46,.58))
	for x in range(32,720,82):
		var y:=ground(profile,x)
		block(m,x,y+2,9,54,-12,-44,Color(.49,.29,.27))

func cottage(brick:RefCounted,timber:RefCounted,glass:RefCounted,x:float,y:float,w:float,h:float,z:float,kind:int)->void:
	var oak:=Color(.63,.31,.32)
	var stone:=Color(.74,.38,.68)
	var roof_tag:=Color(.71,.28,.34)
	block(brick,x,y-h,w,h,z,z-70,stone)
	block(brick,x-5,y-4,w+10,5,z+6,z-72,stone.lightened(.18))
	for level in [y-h+5,y-h+11,y-h*.44,y-12]:
		block(brick,x-2,level,w+4,2,z+2,z-71,stone.lightened(.12))
	for i in [x+4,x+w-5]:
		column(timber,i,y,h+3,z+4,4.,oak)
		block(timber,i-4,y-h+4,8,3,z+11,z-68,oak.lightened(.17))
	var dx:=x+w*(.63 if kind%2==0 else .36)
	block(timber,dx-8,y-30,16,30,z+1,z-3,oak.darkened(.36))
	for j in 5:block(timber,dx-7+j*3,y-29,1,26,z+2,z-1,oak.lightened(.11))
	block(timber,dx-11,y-32,22,3,z+5,z-11,oak)
	var wx:float=x+w*(.30 if kind%2==0 else .69)
	for floor_y in [y-h+17.,y-h+35.]:
		block(timber,wx-9,floor_y,18,12,z+1.,z-2.,oak.darkened(.29))
		block(glass,wx-7,floor_y+2.,14,8.,z+1.3,z+.7,Color(.93,.96,.65))
		for u in [-6.,0.,6.]:block(timber,wx+u,floor_y+1.,.7,11.,z+3.,z-.3,oak)
		block(brick,wx-11,floor_y+11.,22,1.5,z+4,z-7,stone)
	roof(timber,x-13,y-h-1,w+26,z+13,z-79,20+kind%3*5,roof_tag)
	block(brick,x+w-19,y-h-27,7,18,z-20,z-34,stone.darkened(.03))

func hood(stone:RefCounted,timber:RefCounted,glass:RefCounted,x:float,y:float,w:float,h:float,z:float,rooted:bool)->void:
	var high:=y-h
	var paper:=Color(.71,.37,.44)
	var trunk:=Color(.62,.32,.54)
	column(stone,x,y,h,z-4,10,trunk)
	for stem in [-w*.42,w*.43]:
		column(timber,x+stem,y,h*.63,z+6,3.5,trunk.lightened(.12))
	var rr:=w*.5
	var rx:=w*.29
	var by:=h*.31
	var slices:=16
	for j in slices:
		var a:float=TAU*float(j)/slices
		var b:float=TAU*float(j+1)/slices
		var P:=v(x+cos(a)*rr,high+sin(a*2.4)*3.,z+sin(a)*rx)
		var Q:=v(x+cos(b)*rr,high+sin(b*2.4)*3.,z+sin(b)*rx)
		var cap:=v(x-3,high-by,z-5)
		var base:=v(x,high+4,z)
		var up:=Vector3(cos((a+b)*.5)*.39,.85,sin((a+b)*.5)*.5).normalized()
		timber.face(cap,P,Q,Q,up,paper.lightened(.1 if j%5==0 else .0) if rooted else paper.darkened(.25))
		glass.face(P,base,Q,Q,Vector3.DOWN,Color(.78,.80 if j%2==0 else .52,.73))
	for j in 7:
		var k:=float(j)*.151
		block(glass,x+lerpf(-rr*.76,rr*.76,k),high+3+sin(k*PI)*3.2,1.75,7+float(j%3),z+rx*sqrt(maxf(0.,1.-pow(k*2-1,2)))-2.,z,Color(.86,.91,.62))
	if rooted:
		block(timber,x-w*.44,y-12,w*.84,4,z+9,z-24,trunk.lightened(.17))
		for j in 4:block(glass,x-w*.37+j*w*.2,y-15,4,2,z+12,z+9,Color(.86,.86,.62))

func build(profile:Array)->void:
	var m:=Batch.new();var craft:=Batch.new();var warmed:=Batch.new()
	for i in 10:
		var x:float=8.+float(i)*92.
		var y:=ground(profile,x)
		var h:float=43.+float((i*29+3)%36)
		if zone==0:
			if i in [0,1,4,6,8]:cottage(m,craft,warmed,x-56,y-11,72.+float(i%3)*7.,h,-62.-float(i%2)*22.,i)
			elif i in [2,3,5,7,9]:
				# Open cloister: windows are viewing holes, not applied rectangles.
				var arch:=Color(.50,.24,.60)
				for q in [-20.,29.]:column(m,x+q,y-9,h*.92,-52,8.,arch)
				for j in 10:
					var tx:float=x-20.+float(j)*5.45
					var up:float=h*.50*sin(PI*float(j)/9.)
					block(m,tx-3.,y-h*.68-up,6.2,5.,-45,-89,arch.lightened(.1 if j%2==0 else .0))
				roof(craft,x-38,y-h-h*.20,88.,-38,-106,14.,arch.darkened(.15))
			var back:=Color(.41,.17,.52)
			block(m,x-96,y-69,42,78,-217.,-279.,back)
			roof(craft,x-108,y-68,68,-213,-280,12.+i%4*3.,back)
		else:
			hood(m,craft,warmed,x-41.,y-9.,67.+float(i%3)*13.,h,-58.-float(i%3)*18.,i!=3)
			hood(m,craft,warmed,x-100.,y-46.,91.+float(i%2)*10.,55.+i%4*11.,-205.-float(i%2)*25.,false)
	for i in 8:
		var x:=52.+float(i)*93.
		var y:=ground(profile,x)
		var t:=Color(.61,.35,.60)
		var h:=30.+float(i%3)*7.
		var rz:=-27.
		column(craft,x,y-1,h,rz,3.5,t)
		block(craft,x-6,y-h-2,22,2.5,rz+4,rz-1,t.lightened(.18))
		block(craft,x+13,y-h,2,7,rz+4,rz+.6,t)
		block(warmed,x+10,y-h+7,8,12,rz+4,rz-4,Color(.85,.93,.75))
		for o in [10.,17.5]:block(craft,x+o,y-h+8,.7,11,rz+4.3,rz+3,t.darkened(.21))
		block(craft,x+7.9,y-h+5,12,2,rz+4.9,rz-5.,t)
		block(craft,x+8.5,y-h+18,11,2,rz+4.9,rz-5.,t)
		# Convert the lantern point to the authored gameplay plane (z=0).
		fixtures.append(Vector2(x+14.,y-h+11.))
	# Merchant shelter, with a deep overhang and tiered product benches.
	var s:=245.
	var sy:=ground(profile,s)
	for i in [-29.,29.]:column(craft,s+i,sy-1,59,-23,3.5,Color(.59,.32,.44))
	roof(craft,s-35.,sy-60.,70.,-16.,-81.,13.,Color(.72,.32,.55))
	block(craft,s-27.,sy-16.,54.,14.,-17.,-67.,Color(.59,.27,.45))
	for x in [-21.,-9.,14.,20.]:
		block(m,s+x,sy-23.,7.,8.,-24.,-46.,Color(.69,.42,.63))
		block(warmed,s+x+1.,sy-24.,4.,2.,-22.,-42.,Color(.82,.83,.60))
	# Stone embankment or rope boardwalk tracks the exact old walk path.
	deck(m if zone==0 else craft,profile)
	var edge:=Color(.60,.33,.59)
	for x in range(27,719,25):
		var y:=ground(profile,x)
		column(craft,x,y,12.,-48.,2.8,edge)
		if x+25<720:
			var y2:=ground(profile,x+25.)
			var sag:=4. if zone==1 else 0.
			craft.face(v(x,y-10.,-49.),v(x+12.5,(y+y2)*.5-10.+sag,-49.),v(x+12.5,(y+y2)*.5-8.+sag,-48.),v(x,y-8.,-48.),Vector3.BACK,edge.lightened(.1))
			craft.face(v(x+12.5,(y+y2)*.5-10.+sag,-49.),v(x+25,y2-10.,-49.),v(x+25,y2-8.,-48.),v(x+12.5,(y+y2)*.5-8.+sag,-48.),Vector3.BACK,edge.lightened(.1))
	for batch in [m,craft,warmed]:
		var mat:=surface([m,craft,warmed].find(batch))
		triangles+=batch.points.size()/3
		rig.add_child(batch.make(mat))
