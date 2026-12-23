extends Node2D
## World-space weather: emitters are authored chamber air volumes, not a layer of
## noise glued to the monitor. The playfield clips them to open air above its bed.
const PROFILES:=[
	["moon_pollen","b8e6ee","ead4aa",-6.,13.,11],["lantern_spores","8ce5c1","e7f18f",5.,-12.,14],
	["kiln_embers","eb8a48","ffdf92",-7.,-31.,15],["bell_snow","a4c7df","fff6eb",-13.,24.,21],
	["tide_bubbles","64afba","c2ebe0",2.,-14.,11],["wind_sand","bb9169","edc28c",-52.,7.,16],
	["lacquer_petals","c66c80","efa09d",-17.,15.,13],["slant_rain","68879e","acccd1",-26.,58.,18],
	["archive_leaves","af926e","e8d8a2",7.,10.,9],["prism_dust","a597d5","dfd5fc",-3.,-7.,12],
	["falling_stars","8fabb9","edddae",11.,10.,10],["dawn_silk","ce9c9f","ffe3ba",14.,-8.,12]]
var stage:Node2D
var cells:Dictionary={}
var cell:=Vector2.ONE
var oy:=0.0
var clk:=0.0
var slow:=0.0
var hue:Color
var gild:Color
var climate:Array
var sample_count:=0
var last_center:=Vector2(INF,INF)
func setup(s:Node2D)->void:
	stage=s;name="BiomeWeather";z_index=-2
	texture_filter=CanvasItem.TEXTURE_FILTER_NEAREST
	var g:Dictionary=s.geometry
	cell=Vector2(g.cell[0],g.cell[1]);oy=float(g.origin[1])
	for r in g.beds:cells[Vector2i(r[0],r[1])]=float(r[2])
	climate=PROFILES[s.zone];hue=Color(climate[1]);gild=Color(climate[2])
	apply_grade(s.lighting.grade)
func apply_grade(mode:int)->void:
	visible=mode==2
	set_process(visible)
	if visible:queue_redraw()
func _process(dt:float)->void:
	if not stage or not stage.eye:return
	var motion:bool=stage.eye.allow_shake
	var centre:Vector2=stage.eye.get_screen_center_position()
	if motion:clk+=minf(dt,.1)
	slow+=dt
	# Static weather for reduced motion. Never trigger a fresh 3D viewport draw.
	if (motion and slow>=1./28.) or centre.distance_squared_to(last_center)>2.:
		slow=0.;last_center=centre;queue_redraw()
func _draw()->void:
	if not stage or not stage.eye:return
	var view:Vector2=stage.eye.get_screen_center_position()
	var x0:=floori((view.x-248.)/cell.x)
	var x1:=floori((view.x+248.)/cell.x)
	var y0:=floori((view.y-142.-oy)/cell.y)
	var y1:=floori((view.y+142.-oy)/cell.y)
	sample_count=0
	for j in range(y0,y1+1):
		for i in range(x0,x1+1):
			var id:=Vector2i(i,j)
			if not cells.has(id):continue
			var floor_y:float=cells[id]
			var ceiling:=float(j)*cell.y+oy
			var h:=floor_y-ceiling-8.
			if h<24.:continue
			var seed_i:=absi(i*31+j*73+int(stage.room)*17+int(stage.zone)*59)
			var wind:=float(climate[3])
			var lift:=float(climate[4])
			var z:int=stage.zone
			# Quiet covered chambers let through only a small spill near the glass.
			var open:bool=((i*17+j*31+int(stage.room)*11+z*13)%11) in [1,3,6,8,10]
			var count:=int(climate[5]) if open else maxi(3,int(climate[5])/2)
			for k in count:
				var m:=seed_i+k*67
				var frac:=float((m*17)%97)/97.
				var depth:=.48+.52*frac
				var local_x:=fposmod(m*4.79+clk*wind*depth+sin(clk*(.52 if z!=7 else .13)+m)*5.,cell.x-14.)+7.
				var local_y:=fposmod(m*7.89+clk*lift*depth,h)
				var pos:=Vector2(i*cell.x+local_x,ceiling+4.+local_y).round()
				var blend:=smoothstep(0.,6.,local_y)*smoothstep(0.,8.,h-local_y)
				var a:float=(.29+frac*.40)*blend*(1.0 if open else .58)
				if z in [0,1,9,10]:a*=.69+.31*sin(clk*.8+m)
				if z==3:a=minf(.94,a*1.45+.06)
				if a<.055:continue
				sample_count+=1
				var c:=hue.lerp(gild,frac)
				c.a=a
				_mark(z,pos,c,depth,m)
			# Local surface responses: soft snow lint and rain rings lie inside
			# that bed, not across a shaft. Never paint a new ledge or touch physics.
			if open and z in [3,7,4]:
				for n in 3:
					var px:=i*cell.x+12.+fposmod(seed_i*3.51+n*43.,cell.x-24.)
					var phase:=fposmod(clk*(.69 if z==7 else .32)+n*.29,1.)
					if z==3:
						draw_line(Vector2(px,floor_y-1),Vector2(px+4+n,floor_y-1),Color(gild,.37),1)
					elif phase<.68:
						var wide:=2.+phase*9.
						draw_line(Vector2(px-wide,floor_y-1),Vector2(px+wide,floor_y-1),Color(gild,(.68-phase)*.49),1)
	# Larger near flurries are concentrated in the projected *open* area of a lit
	# window; no full-screen flakes in front of characters or boss warnings.
	if stage.zone in [1,2,3,7] and stage.stage_depth and stage.stage_depth.enabled:
		_window_air(view)

func _window_air(view:Vector2)->void:
	var depth=stage.stage_depth
	if not depth.eye:return
	var camera:Camera3D=depth.eye
	var z:int=stage.zone
	var used:=0
	for box:AABB in depth.weather_windows:
		var c:=box.get_center()
		if absf(c.x-view.x)>610. or absf(c.y-view.y)>340.:continue
		var a:=camera.unproject_position(Vector3(box.position.x,-box.position.y,c.z))
		var b:=camera.unproject_position(Vector3(box.end.x,-box.end.y,c.z))
		var glass:=Rect2(a,b-a).abs().grow(-2.)
		if not glass.intersects(Rect2(0,0,480,270)) or glass.size.x<8. or glass.size.y<9.:continue
		var count:=16 if z==3 else 8
		for n in count:
			if used>=76:return
			used+=1
			var phase:=float(n)+floorf(c.x*.13+c.y*.31)
			var k:=fposmod(phase*.41,1.)
			var down:=float(climate[4])*(.46+k*.37)
			var sx:=fposmod(n*11.37+clk*float(climate[3])*.55+sin(clk*.86+phase)*2.7,glass.size.x)
			var sy:=fposmod(n*19.36+phase*.7+clk*down,glass.size.y)
			var fade:=smoothstep(0.,4.,sy)*smoothstep(0.,4.,glass.size.y-sy)
			var p:Vector2=(glass.position+Vector2(sx,sy)+view-Vector2(240,135)).round()
			var color:=hue.lerp(gild,.48+k*.52)
			color.a=(.52+k*.39)*fade
			_mark(z,p,color,.68+k*.32,n+27)
			if z==3 and k>.73 and fade>.50:
				draw_rect(Rect2(p-Vector2(1,0),Vector2(3,1)),Color(gild,.69*fade))
				draw_rect(Rect2(p-Vector2(0,1),Vector2(1,3)),Color(gild,.48*fade))
func _mark(zone:int,p:Vector2,c:Color,depth:float,seed_i:int)->void:
	match zone:
		0,3:
			draw_rect(Rect2(p,Vector2(2,1) if depth>.70 else Vector2.ONE),c)
			if depth>.89:draw_line(p-Vector2(0,1),p+Vector2(0,1),Color(c,c.a*.66),1)
		1:
			if depth>.80:draw_circle(p,2.5,Color(c,c.a*.14))
			draw_rect(Rect2(p,Vector2.ONE),c)
		2:
			draw_line(p,p+Vector2(1,2.+depth*2.),Color(c,c.a*.45),1)
			draw_rect(Rect2(p,Vector2(2,1)),c)
		4:
			if depth>.72:draw_arc(p,1.7,2.4,5.7,4,c,1)
			else:draw_rect(Rect2(p,Vector2.ONE),c)
		5,7:
			var d:=Vector2(5.+depth*3.,-1.) if zone==5 else Vector2(2.+depth, -(4.+depth*4.))
			draw_line(p,p+d,Color(c,c.a*.62),1)
		6,8:
			var s:=1. if sin(clk+seed_i)>0 else -1.
			draw_line(p,p+Vector2(2.,s),c,1)
			if depth>.70:draw_rect(Rect2(p+Vector2(1,-s),Vector2(2,1)),Color(c,c.a*.77))
		9,10:
			draw_rect(Rect2(p,Vector2.ONE),c)
			if depth>.91:draw_line(p-Vector2(1,0),p+Vector2(1,0),Color(c,c.a*.62),1)
			if zone==10 and depth>.94:draw_line(p,p-Vector2(2,2),Color(c,c.a*.4),1)
		11:
			draw_line(p-Vector2(2,1),p,c,1)
			draw_line(p,p+Vector2(3,0),Color(c,c.a*.57),1)
