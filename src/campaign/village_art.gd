extends RefCounted
## Pixel silhouettes built for the two streets. All positions are in village-world pixels.
const INK := Color("#202239")
const SKIN := Color("#f2b68d")
const TILE := Color("#7387a6")
const RUST := Color("#c46f55")
const GOLD := Color("#ffd58b")
const MOSS := Color("#77bda4")
const PALE := Color("#d9eace")

static func box(c: Control,x: float,y: float,w: float,h: float,col: Color) -> void:
	c.draw_rect(Rect2(roundf(x),roundf(y),w,h),col)

static func poly(c: Control,points: Array,col: Color) -> void:
	var p := PackedVector2Array()
	for v in points: p.append(Vector2(v[0],v[1]).round())
	c.draw_colored_polygon(p,col)

static func line(c: Control,a: Vector2,b: Vector2,col: Color,weight := 1.0) -> void:
	c.draw_line(a.round(),b.round(),col,weight)

static func lantern(c: Control,x: float,y: float,on: bool) -> void:
	line(c,Vector2(x,y-11),Vector2(x,y-4),INK)
	if on:
		c.draw_circle(Vector2(x,y),12,Color(GOLD,0.09))
		c.draw_circle(Vector2(x,y),7,Color(GOLD,0.17))
	box(c,x-4,y-4,8,9,INK)
	box(c,x-3,y-3,6,7,GOLD if on else TILE)
	box(c,x-1,y-3,2,7,Color("#fff7cd") if on else INK)
	box(c,x-3,y+5,6,2,RUST)
	box(c,x,y+7,1,4,RUST)

static func cottage(c: Control,x: float,y: float,w: int,h: int,variant: int,lit: bool) -> void:
	box(c,x,y-h,w,h,Color("#849aa7"))
	box(c,x+3,y-h,w-6,h,Color("#b4b8ad"))
	for i in 3:
		box(c,x+6+i*(w/3),y-h+9+i*4,4+i,2,TILE)
	box(c,x+w-22,y-19,12,19,INK)
	box(c,x+w-19,y-18,7,18,Color("#62535d"))
	box(c,x+12,y-h+9,12,12,INK)
	box(c,x+14,y-h+11,8,8,GOLD if lit else Color("#678197"))
	box(c,x+17,y-h+10,2,11,INK)
	var top := y-h
	poly(c,[[x-10,top+3],[x+5,top-7],[x+w*0.60,top-19-variant*2],[x+w+10,top+2],[x+w-2,top+6],[x+5,top+7]],INK)
	poly(c,[[x-6,top+1],[x+w*0.6,top-16-variant*2],[x+w+4,top],[x+4,top+4]],TILE)
	for i in 6:
		box(c,x+i*(w/6),top+2,7,2,Color("#56617c"))
	box(c,x+w-12,top-28,6,18,Color("#61596b"))
	lantern(c,x+w-4,top+15,lit)

static func mushroom(c: Control,x: float,y: float,scale_x: float,col: Color,phase: float) -> void:
	var h := scale_x*0.77
	box(c,x-4,y-h,8,h,Color("#759888"))
	box(c,x-3,y-h,3,h,Color("#a9c7aa"))
	poly(c,[[x-scale_x,y-h],[x-scale_x+4,y-h-9],[x-6,y-h-scale_x*0.56],[x+6,y-h-scale_x*0.55],[x+scale_x-4,y-h-10],[x+scale_x,y-h],[x+10,y-h+4],[x-13,y-h+3]],INK)
	poly(c,[[x-scale_x+2,y-h-2],[x-5,y-h-scale_x*0.52],[x+5,y-h-scale_x*0.52],[x+scale_x-2,y-h-2],[x+9,y-h+1],[x-11,y-h]],col)
	for i in 4:
		box(c,x-scale_x*0.54+i*scale_x*0.32,y-h-5-i%2*4,3,2,PALE)
	c.draw_circle(Vector2(x,y-h+4),8+sin(phase),Color(MOSS,0.12))

static func air(c:Control,area:int,cam:float,t:float)->void:
	var pigment:=Color("c7dedb") if area==0 else Color("b3ed9f")
	for n in 26:
		var z:=.4+float(n%7)*.09
		var x:=fposmod(n*49.3-cam*z+t*(7 if area==0 else -3)*z+sin(t*.42+n)*5.,490.)-5.
		var y:=36.+fposmod(n*29.8+t*(7 if area==0 else -8)*z,118.)
		if area==1 and n%6==0:c.draw_circle(Vector2(x,y),2.5,Color(pigment,.12))
		box(c,x,y,2 if area==0 else 1,1,Color(pigment,.38+.16*sin(t*.5+n)))

static func lamp_is_on(i:int,progress:float,finished:bool)->bool:
	return finished or i in [0,4] or progress>float(i+1)*.10

static func ferry_x(progress:float,finished:bool)->float:
	return 30.+progress*570. if progress>0. and not finished else 600. if finished else 30.

static func cast_street(c:Control,at:Vector2,wx:float,height:float,light:Vector3,surface:Callable)->void:
	box(c,at.x-5,at.y,10,2,Color("191b31",.42))
	if light.z<=.035:return
	var span:=height*light.x
	var grade:float=surface.call(wx+span)-surface.call(wx)
	var far:=at+Vector2(span,clampf(grade,-3.,3.)+height*light.y)
	c.draw_colored_polygon(PackedVector2Array([at+Vector2(-5,0),far+Vector2(-3,-1),far+Vector2(1,-3),far+Vector2(5,1),at+Vector2(6,2)]),Color("191b31",.46*sqrt(light.z)))
static func street(c: Control,area: int,camera: float,clock: float,progress: float,finished: bool,surface: Callable) -> void:
	var water := area==0
	var dark := Color("#393d58") if water else Color("#213e45")
	var accent := Color("#91b3cd") if water else MOSS
	# Far bank drifts slowly; the masonry and boardwalk track actual walk coordinates.
	for i in 9:
		var far := i*93.0-fposmod(camera*0.24,93.0)-32
		if water:
			box(c,far,124-i%3*8,46,48,dark)
			poly(c,[[far-8,124-i%3*8],[far+19,107-i%3*8],[far+52,124-i%3*8]],dark)
		else:
			mushroom(c,far,153,18+i%3*7,Color("#447e73"),clock+i)
	box(c,0,148,480,78,Color("#526d86") if water else Color("#31575b"))
	for i in 25:
		var shimmer := fposmod(i*43-camera*0.45+clock*(1+i%2),498)-9
		box(c,shimmer,152+i%12*4,8+i%8,1,Color(accent,0.52))
	if water:
		# A lit ferry answers the shore lights and remains moored on subsequent visits.
		var boat := ferry_x(progress,finished)-camera
		var by := 146.0+roundf(sin(clock*1.6))
		poly(c,[[boat-19,by-3],[boat+21,by-3],[boat+14,by+2],[boat-11,by+2]],INK)
		box(c,boat-10,by-5,21,2,RUST)
		line(c,Vector2(boat+4,by-4),Vector2(boat+3,by-22),INK,2)
		line(c,Vector2(boat+2,by-21),Vector2(boat+11,by-21),GOLD)
		lantern(c,boat+10,by-15,finished or progress>0.25)
	else:
		# The chorus tightens three luminous strands between the bridge posts.
		for strand in 3:
			var a := Vector2(260-camera,135+strand*3)
			var tension := 1.0 if finished else progress
			for k in range(1,37):
				var u := k/36.0
				var b := Vector2(260+u*277-camera,135+strand*3+sin(u*PI)*(15-12*tension))
				if u<=tension: line(c,a,b,PALE if strand==1 else MOSS)
				a = b
			if tension>0:
				var pulse := clampf(tension*1.75-0.2,0,1)
				box(c,260+pulse*277-camera-2,134+strand*3+sin(pulse*PI)*(15-12*tension),3,2,GOLD)
	for i in 8:
		var wx := 52.0+i*93
		var x := wx-camera
		var y: float = surface.call(wx)
		if water:
			if i in [1,3,5,7]: cottage(c,x-31,y-8,62,36+i%3*7,i%3,lamp_is_on(i,progress,finished))
			else:
				box(c,x-2,y-22,4,24,INK)
				line(c,Vector2(x-13,y-22),Vector2(x+14,y-22),TILE,3)
				lantern(c,x+10,y-15,lamp_is_on(i,progress,finished))
		else:
			if i in [0,2,5,7]: mushroom(c,x,y-4,26+i%3*5,MOSS if i%2 else Color("#9c8cbd"),clock+i)
			else:
				box(c,x-2,y-21,4,25,Color("#624d49"))
				line(c,Vector2(x,y-16),Vector2(x+92,y-15),Color("#81a897"),2)
	var profile: Array = c.data.ground
	var bed := [[-camera,224]]
	for v in profile: bed.append([v[0]-camera,v[1]])
	bed.append([float(c.data.width)-camera,224])
	poly(c,bed,Color("#465165") if water else Color("#413c40"))
	for i in range(profile.size()-1):
		var a := Vector2(profile[i][0]-camera,profile[i][1])
		var b := Vector2(profile[i+1][0]-camera,profile[i+1][1])
		line(c,a+Vector2.DOWN*3,b+Vector2.DOWN*3,INK,5)
		line(c,a,b,GOLD.darkened(0.28) if not water else TILE.lightened(0.15),3)
	for i in 46:
		var wx := i*16.0
		var y: float = surface.call(wx)
		if water:
			box(c,wx-camera,y+6+(i%3)*4,6+i%5,2,TILE.darkened(0.24))
		else:
			line(c,Vector2(wx-camera,y),Vector2(wx-camera-3,y+4),INK)
			if finished or progress>wx/720.0:
				box(c,wx-camera,y+6,3,2,Color("#b9ecc2"))
	# A real landmark at the far end changes once the communal scene is complete.
	var endx := 617.0-camera
	var ey: float = surface.call(617.0)
	box(c,endx-2,ey-53,4,53,INK)
	line(c,Vector2(endx-23,ey-52),Vector2(endx+23,ey-52),accent,3)
	for j in 3:
		if water: lantern(c,endx-16+j*16,ey-39+6*(j%2),finished or progress>(j+1)*0.19)
		else:
			var sag := (1.0-progress)*6.0 if not finished else 0.0
			line(c,Vector2(endx-22,ey-43+j*4),Vector2(endx,ey-39+j*4+sag),MOSS)
			line(c,Vector2(endx,ey-39+j*4+sag),Vector2(endx+22,ey-43+j*4),PALE)
	box(c,42-camera,surface.call(42.0)-24,3,25,INK)
	box(c,32-camera,surface.call(42.0)-27,22,9,RUST)

static func person(c: Control,who: int,p: Vector2,clock: float,perform: float) -> void:
	var x := roundf(p.x)
	var y := roundf(p.y)
	var bob := roundf(sin(clock*2.0+who)*0.8)
	var child := who==2
	var h := 20 if child else 27
	var cloth: Color = [Color("#c37c66"),Color("#6885a6"),Color("#e3b15f"),Color("#80ae84"),Color("#ac80b0"),Color("#839aaf")][who]
	box(c,x-6,y-2,5,2,INK)
	box(c,x+2,y-2,5,2,INK)
	poly(c,[[x-4,y-h+8+bob],[x+4,y-h+8+bob],[x+8,y-3],[x-7,y-3]],cloth)
	box(c,x-4,y-h+bob,9,9,SKIN)
	box(c,x-4,y-h-2+bob,9,4,INK)
	box(c,x+3,y-h+3+bob,1,1,INK)
	box(c,x-4,y-10,10,2,cloth.darkened(0.4))
	var lift := roundf(perform*4.0)
	match who:
		0: # A grey bun and a repaired porcelain bowl.
			box(c,x-7,y-h-3+bob,5,6,TILE)
			box(c,x+5,y-14-lift,8,4,PALE)
			box(c,x+7,y-10-lift,4,2,TILE)
		1: # Straw brim and ferry pole.
			box(c,x-9,y-h+bob,18,3,GOLD)
			box(c,x-4,y-h-4+bob,8,4,GOLD.darkened(0.2))
			line(c,Vector2(x+8,y),Vector2(x+14,y-38-lift),Color("#c09c77"),2)
		2:
			box(c,x-6,y-h+bob,3,7,INK); box(c,x+4,y-h+bob,3,6,INK)
			lantern(c,x+10,y-6-lift,true)
		3:
			box(c,x-8,y-h-1+bob,16,3,MOSS)
			box(c,x-4,y-h-5+bob,8,4,MOSS)
			box(c,x-10,y-16,6,9,Color("#b99669"))
		4:
			box(c,x-5,y-h-1+bob,11,2,RUST)
			box(c,x-7,y-h+2+bob,3,7,RUST)
			line(c,Vector2(x+5,y-14),Vector2(x+13,y-13-lift),PALE,2)
		5:
			box(c,x+1,y-h+6+bob,4,6,PALE)
			line(c,Vector2(x+9,y),Vector2(x+9,y-19-lift),Color("#c09c77"),2)

static func waystone(c:Control,at:Vector2,area:int)->void:
	var cool:=Color("#668bad") if area==0 else Color("#567562")
	var x:=at.x
	var y:=at.y
	poly(c,[[x-12,y],[x-8,y-5],[x+9,y-5],[x+13,y-1],[x+6,y+1],[x-10,y+1]],Color("#242037"))
	box(c,x-4,y-26,8,25,cool.darkened(.43))
	box(c,x-3,y-24,2,22,cool)
	box(c,x+3,y-25,2,23,cool.darkened(.64))
	box(c,x-5,y-8,11,3,cool)
	poly(c,[[x-27,y-30],[x-21,y-36],[x+24,y-36],[x+28,y-31],[x+25,y-20],[x-26,y-20]],INK)
	box(c,x-25,y-34,51,1,cool.lightened(.30))
	box(c,x-25,y-21,49,1,cool)
	box(c,x-23,y-32,1,9,GOLD.darkened(.37))
	box(c,x+23,y-32,1,9,GOLD.darkened(.37))

static func diorama_cues(c:Control,area:int,camera:float,clock:float,progress:float,done:bool,surface:Callable)->void:
	# The glows are anchored to the modeled lights, not attached to the camera.
	for i in c.street_set.fixtures.size():
		var lamp:Vector2=c.street_set.fixtures[i]
		if lamp.x-camera < -28. or lamp.x-camera > 510.:continue
		var on:bool=lamp_is_on(i,progress,done) if area==0 else i in [0,2,5,7] or done
		if not on:continue
		var x:=240.+(lamp.x-camera-240.)*.918
		var y:=135.+(lamp.y-135.)*.918
		var shade:=Color("#f4d394") if area==0 else Color("#a8eac2")
		c.draw_circle(Vector2(x,y),10.,Color(shade,.055))
		c.draw_circle(Vector2(x,y),6.,Color(shade,.085))
		for j in 3:
			var xx:=x-3.+float(j)*2.8
			box(c,xx,y+4.+float(j%2)*2.,1.,2.,Color(shade,.56))
	# Story effects are kept on the far bank/understory and light seals along
	# the bridge. They do not change the route or cover the 2D actor feet.
	if area==0 and (progress>0. or done):
		var boat:=ferry_x(progress,done)
		var x:=240.+(boat-camera-240.)*.69
		var y:=110.+roundf(sin(clock*1.6))
		poly(c,[[x-17,y-1],[x+23,y-1],[x+12,y+4],[x-9,y+4]],Color("#533e54"))
		line(c,Vector2(x-13,y),Vector2(x+18,y),Color("#96807b"))
		lantern(c,x+6,y-12,done or progress>.25)
	elif area==1 and (progress>0. or done):
		var tension:=1. if done else progress
		for i in range(1,13):
			if float(i)/12.>tension:break
			var wx:=261.+i*17.
			var y:float=surface.call(wx)+3.0
			var center:=Vector2(wx-camera,y)
			c.draw_circle(center,4.0,Color("#8fddbb",.14))
			box(c,center.x-2.,center.y,4.,1.,Color("#b6ebce",.72))
