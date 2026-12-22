extends RefCounted
## Architectural glyphs at the game’s native pixel grid. These are drawn once in
## world space. Each chapter's mid layer uses its own way of bearing weight.
var n: CanvasItem
var low: Color
var mid: Color
var gleam: Color

func configure(canvas: CanvasItem,a: Color,b: Color,g: Color) -> void:
	n=canvas;low=a;mid=b;gleam=g

func rect(x: float,y: float,w: float,h: float,c: Color) -> void:
	n.draw_rect(Rect2(roundf(x),roundf(y),roundf(w),roundf(h)),c)

func chain(points: Array,c: Color,w:=1.0) -> void:
	var q:=PackedVector2Array()
	for v in points:q.append(Vector2(v).round())
	n.draw_polyline(q,c,w)

func fill(points: Array,c: Color) -> void:
	var q:=PackedVector2Array()
	for v in points:q.append(Vector2(v).round())
	n.draw_colored_polygon(q,c)

func bar(a: Vector2,b: Vector2,c: Color,w:=1.0) -> void:
	n.draw_line(a.round(),b.round(),c,w,false)

func arc(p: Vector2,r: float,start: float,stop: float,c: Color,w:=1.0) -> void:
	n.draw_arc(p.round(),r,start,stop,maxi(8,ceili(r*.38)),c,w,false)

func bay(r: Rect2,z: int,variant: int,open: bool) -> void:
	var a:=r.position
	var c:=r.get_center()
	var b:=r.end
	var w:=r.size.x
	var h:=r.size.y
	match z:
		0:
			var inset:=maxf(9,w*.10)
			var p:=Vector2(c.x,a.y+h*.26)
			var rad:=w*.50-inset
			for d in [-1,1]:
				rect(c.x+rad*d-4,p.y,8,b.y-p.y,low)
				rect(c.x+rad*d+d-1,p.y,2,b.y-p.y,mid)
				rect(c.x+rad*d-7,b.y-7,14,6,mid)
			arc(p,rad,PI,TAU,low,9);arc(p,rad+3,PI,TAU,mid,1)
			for j in 8:
				var ang:=PI+(j+.5)*PI/8.0
				bar(p+Vector2.RIGHT.rotated(ang)*(rad-3),p+Vector2.RIGHT.rotated(ang)*(rad+3),gleam,1)
			if variant%3==0:
				# Cast porcelain bell, shadow plus curved highlights and its clapper.
				var q:=Vector2(c.x,p.y+22)
				bar(Vector2(q.x,a.y),q,mid,3)
				fill([q+Vector2(-8,1),q+Vector2(-12,7),q+Vector2(-16,25),q+Vector2(-23,34),q+Vector2(23,34),q+Vector2(16,25),q+Vector2(12,7),q+Vector2(8,1)],mid)
				chain([q+Vector2(-7,6),q+Vector2(-12,25),q+Vector2(-16,30),q+Vector2(16,30)],gleam)
				chain([q+Vector2(4,8),q+Vector2(-1,18),q+Vector2(3,25),q+Vector2(1,29)],low)
				rect(q.x-3,q.y+34,6,7,low)
			elif not open:
				rect(c.x-6,p.y+13,12,24,low)
				arc(Vector2(c.x,p.y+14),5,PI,TAU,gleam,1)
				rect(c.x-2,p.y+19,4,11,gleam)
		1:
			var root:=Vector2(a.x+w*.28,b.y)
			chain([root,root+Vector2(13,-27),root+Vector2(3,-52),root+Vector2(w*.24,-h*.89)],low,9)
			for i in 4:
				var p:=Vector2(a.x+w*(.18+.22*i),a.y+h*(.18+((i+variant)%3)*.18))
				chain([root,p+Vector2(2,19),p],mid,3)
				var e:=w*(.08+.03*(i%3))
				fill([p-Vector2(e,0),p+Vector2(-e*.5,-6),p+Vector2(e*.4,-9),p+Vector2(e,2),p+Vector2(e*.6,5),p+Vector2(-e*.5,6)],mid)
				bar(p-Vector2(e*.63,-1),p+Vector2(e*.63,2),gleam)
		2:
			var high:=a.y+14+float(variant%3)*7.0
			var foot:=b.y-8.0
			rect(a.x,high,w,9,low);rect(a.x,high+1,w,2,gleam)
			for x in [a.x+12,b.x-14]:
				rect(x-4,high,9,foot-high,low);rect(x-2,high,2,foot-high,mid)
				rect(x-7,foot,15,7,mid)
				for yy in range(int(high)+11,int(foot)-1,16):rect(x-2,yy,4,2,gleam)
			var drum:=c+Vector2(0,7)
			n.draw_circle(drum,20,low)
			arc(drum,15,0,TAU,mid,4)
			var start:=drum+Vector2(-12,7)
			chain([start,start+Vector2(-13,12),Vector2(a.x+11,start.y+12)],mid,5)
			for i in 6:
				var ray:=Vector2.RIGHT.rotated(i*TAU/6)
				bar(drum+ray*3,drum+ray*11,gleam,2)
			rect(drum.x+23,drum.y-6,7,14,low)
			rect(drum.x+25,drum.y-3,2,8,gleam)
		3:
			for i in 4:
				var x:=a.x+w*.12+i*w*.24
				var top:=a.y+9+float((i+variant)%4)*13
				var ridge:=Vector2(x+3,top)
				var base:=Vector2(x,b.y-6)
				fill([base-Vector2(w*.12,0),ridge-Vector2(6,1),ridge+Vector2(4,-4),base+Vector2(w*.13,0)],low)
				fill([ridge+Vector2(4,-4),ridge-Vector2(6,1),base+Vector2(1,-5),base+Vector2(3,0)],mid)
				chain([ridge+Vector2(3,-1),ridge+Vector2(-1,12),base+Vector2(4,-8)],gleam)
		4:
			var p:=Vector2(c.x,a.y+h*.41)
			n.draw_circle(p,w*.27,low)
			arc(p,w*.23,0,TAU,mid,4)
			arc(p,w*.19,0,TAU,gleam,1)
			for j in 7:
				var x:=p.x+(j-3)*w*.049
				rect(x,p.y-w*.13,2,w*.27,mid)
			for j in 3:
				var y:=b.y-9-j*9
				chain([Vector2(a.x+6,y),Vector2(c.x-9,y-2),Vector2(c.x+7,y+1),Vector2(b.x-6,y-1)],mid)
		5:
			var p:=Vector2(c.x,a.y+h*.61)
			var rad:=minf(w*.33,h*.34)
			arc(p,rad,0,TAU,low,10);arc(p,rad+6,0,TAU,mid,2)
			for j in 10:
				var v:=Vector2.RIGHT.rotated(j*TAU/10)
				bar(p+v*(rad*.45),p+v*(rad+4),mid,3)
				bar(p+v*(rad+7),p+v*(rad+12),gleam,2)
			rect(p.x-4,p.y-4,8,8,gleam)
			for j in 3:bar(Vector2(a.x+4,b.y-4-j*5),Vector2(b.x-4,b.y-4-j*5),mid)
		6:
			var p:=Vector2(a.x+w*.14,b.y)
			var q:=Vector2(b.x-w*.16,a.y+10)
			chain([p,p+Vector2(w*.24,-h*.37),c+Vector2(8,2),q],low,9)
			chain([p,p+Vector2(w*.24,-h*.37),c+Vector2(8,2),q],mid,3)
			for j in 5:
				var f:=Vector2(a.x+w*(.15+j*.16),a.y+h*(.18+float((j+variant)%3)*.19))
				var tip:=f+Vector2(12,-11)
				bar(f.lerp(p,.6),tip,mid,2)
				fill([tip+Vector2(-16,-5),tip+Vector2(-4,-9),tip+Vector2(9,-3),tip+Vector2(9,4),tip+Vector2(-6,6)],mid)
				chain([tip+Vector2(-11,-2),tip+Vector2(-2,2),tip+Vector2(7,1)],gleam)
		7:
			var beam:=a.y+h*.30
			chain([Vector2(a.x,beam+4),Vector2(c.x-w*.21,beam+15),Vector2(c.x,beam+19),Vector2(c.x+w*.19,beam+12),Vector2(b.x,beam)],mid,3)
			for i in range(12,int(w)-7,14):
				var x:=a.x+i
				var y:=beam+17-absf(x-c.x)*.22
				bar(Vector2(x,y),Vector2(x,y+22+sin(i)*7),low,2)
				if i%3!=0:fill([Vector2(x,y+3),Vector2(x+10,y+10),Vector2(x,y+23)],mid)
			if not open:
				var p:=c+Vector2(0,17)
				chain([p+Vector2(-22,11),p+Vector2(-3,-21),p+Vector2(22,13),p+Vector2(-22,11)],gleam)
		8:
			var left:=a.x+10.0
			var width:=w-20.0
			rect(left-3,a.y+10,width+6,h-13,low)
			for shelf in range(18,int(h)-8,18):
				var seed:=shelf+variant*4
				for i in range(2,int(width)-3,5):
					var bh:=6+(i*13+seed)%8
					rect(left+i,a.y+shelf-bh,3,bh,mid if i%3 else gleam)
				rect(left,a.y+shelf,width,2,mid)
			for x in [left,b.x-11]:rect(x,a.y+12,3,h-17,mid)
		9:
			for i in 4:
				var p:=Vector2(a.x+w*(.13+.23*i),b.y-7)
				var hh:=h*(.46+.11*float((i+variant)%4))
				var top:=p+Vector2(-5,-hh)
				fill([p-Vector2(7,1),p+Vector2(-11,-hh*.72),top,p+Vector2(9,-hh*.81),p+Vector2(15,-1)],low)
				fill([p-Vector2(7,1),p+Vector2(-11,-hh*.72),top,p+Vector2(0,-hh*.56)],mid)
				chain([top,p+Vector2(1,-hh*.67),p+Vector2(6,-hh*.41),p+Vector2(10,-3)],gleam)
		10:
			var centre:=c+Vector2(0,-8)
			var r0:=minf(w*.31,h*.36)
			arc(centre,r0+2,0,TAU,low,9)
			arc(centre,r0+5,0,TAU,mid,2)
			arc(centre,r0-6,0,TAU,gleam,1)
			for i in 12:
				var v:=Vector2.RIGHT.rotated(i*TAU/12)
				bar(centre+v*(r0-6),centre+v*(r0+2),mid,3)
			bar(centre-Vector2(1,0),centre+Vector2(17,-10),gleam,2)
			n.draw_circle(centre,4,mid)
		11:
			var x:=a.x+7
			rect(x,a.y+9,w-14,5,mid)
			rect(x,b.y-9,w-14,5,mid)
			for i in range(1,int(w)-19,6):
				var p:=Vector2(x+i,a.y+13)
				chain([p,p+Vector2(sin(i)*7,h*.37),p+Vector2(0,h-24)],mid if i%5 else gleam)
			for j in 4:
				var yy:=c.y+j*7-13
				chain([Vector2(x,yy+5),Vector2(c.x-10,yy),Vector2(c.x+10,yy),Vector2(b.x-7,yy-4)],gleam if j==0 else mid)
