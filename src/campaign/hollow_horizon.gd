extends Node2D
## Retained native pixel silhouettes. Views only appear through holes deliberately
## left in the world-space back wall. Static planes move at independent x/y rates.
const BASES := ["#25295c","#144e4b","#512b36","#485577","#174566","#684937",
	"#562a4e","#3d5276","#2d424e","#48326f","#332b64","#643d54"]
var zone: int
var band: int
var dark: Color
var light: Color

func _rect(x: float,y: float,w: float,h: float,c: Color) -> void:
	draw_rect(Rect2(roundf(x),roundf(y),roundf(w),roundf(h)),c)

func _poly(a: Array,c: Color) -> void:
	var p:=PackedVector2Array()
	for v in a:p.append(Vector2(v).round())
	draw_colored_polygon(p,c)

func _draw() -> void:
	var b:=Color(BASES[zone])
	var haze:=b.lerp(light,.25)
	var fog:=b.lerp(dark,.30)
	var rim:=b.lerp(light,.22)
	if band==0:
		for j in 40:
			var y:=-111+j*12
			_rect(-1050,y,2470,12,b.lerp(haze,clampf(1.0-absf(y-64)/229.0,0,1)*.70))
		for j in range(-2,4):
			var p:=Vector2(153+j*450+(zone*42)%130,38+zone%3*17)
			if zone in [0,3,5,7,10,11]:
				var r:=27+zone%4*9
				draw_circle(p,r,haze)
				draw_circle(p-Vector2(0,3),r-4,haze.lerp(light,.19))
				if zone in [0,10]:draw_circle(p+Vector2(13,-5),r-6,haze)
				for k in 4:
					var q:=p+Vector2(-70,k*7+2)
					draw_line(q,q+Vector2(139,1),Color(haze,.48),1)
		for i in range(-25,51):
			_rect(i*45+roundf(sin(i*3.21)*13),26+roundf(cos(i*6.73)*43),2 if i%5 else 3,1,rim)
		for i in range(-8,13):
			var x:=i*123.0
			var h:=158+sin(i*18.39+zone)*56
			_poly([Vector2(x-36,420),Vector2(x+20,h+25),Vector2(x+64,h),Vector2(x+128,h+51),Vector2(x+173,420)],fog)
			_poly([Vector2(x+20,h+25),Vector2(x+64,h),Vector2(x+105,h+33),Vector2(x+67,h+15),Vector2(x+47,h+15)],b)
		return
	for i in range(-16,23):
		var x:=i*89+roundf(sin(i*6.43+zone)*15)
		var y:=247.0+roundf(cos(i*11.7+zone)*35)
		var h:=49+absf(sin(i*.93+zone))*83
		var p:=Vector2(x,y)
		var c:=fog.lerp(dark,.43 if i%2 else .25)
		match zone:
			0:
				_rect(x-19,y-h,39,h+143,c)
				_poly([p+Vector2(-25,-h),p+Vector2(-11,-h-6),p+Vector2(1,-h-28),p+Vector2(13,-h-9),p+Vector2(27,-h)],c)
				for j in 4:_rect(x-12+j%2*17,y-h+17+j*12,5,8,rim)
			1:
				var top:=p-Vector2(5,h)
				draw_line(top,p+Vector2(11,125),c,8)
				_poly([top+Vector2(-36,2),top+Vector2(-16,-18),top+Vector2(11,-22),top+Vector2(29,-15),top+Vector2(36,-3),top+Vector2(22,5)],c)
				for j in 4:_rect(top.x-13+j*8,top.y-6-(j%2)*4,3,2,rim)
			2:
				_rect(x-28,y-h*.51,56,h*.51+151,c)
				for j in 3:
					var q:=p+Vector2(-23+j*17,-h*(.68+j*.21))
					_rect(q.x,q.y,10,h+150,c)
					_rect(q.x-2,q.y,14,3,b)
					draw_line(q+Vector2(6,-6),q+Vector2(16,-19),Color(rim,.38),5)
				for j in 5:_rect(x-21+j*9,y-4,5,3,rim)
			3:
				_poly([p+Vector2(-49,147),p+Vector2(-28,-32),p+Vector2(3,-h-18),p+Vector2(13,-h-11),p+Vector2(46,147)],c)
				_poly([p+Vector2(-8,-h+7),p+Vector2(3,-h-18),p+Vector2(13,-h-11),p+Vector2(19,-h+18),p+Vector2(7,-h+9),p+Vector2(1,-h+19)],rim)
			4:
				_rect(x-22,y-h,44,h+151,c)
				draw_circle(p-Vector2(0,h),22,c)
				draw_arc(p-Vector2(0,h),15,PI,TAU,14,rim,2)
				for j in 3:draw_line(p+Vector2(-35,j*9),p+Vector2(35,j*9),Color(rim,.54),1)
			5:
				_poly([p+Vector2(-53,120),p+Vector2(-31,-15),p+Vector2(-10,-h+17),p+Vector2(14,-h+18),p+Vector2(42,30),p+Vector2(51,123)],c)
				draw_line(p+Vector2(-10,-h+17),p+Vector2(13,-h+18),rim,2)
				draw_line(p+Vector2(13,-h+18),p+Vector2(39,20),rim,2)
			6:
				var tip:=p-Vector2(0,h)
				draw_line(tip,p+Vector2(6,140),c,8)
				for j in 4:
					var q:=tip+Vector2(26*(-1 if j%2 else 1),j*17-1)
					draw_line(tip+Vector2(0,j*21),q,c,4)
					draw_circle(q,12,c)
					_rect(q.x-4,q.y-1,8,2,rim)
			7:
				var q:=p-Vector2(0,h)
				_poly([q+Vector2(-39,5),q+Vector2(-17,-7),q+Vector2(25,-9),q+Vector2(39,8),q+Vector2(16,19),q+Vector2(4,62),q+Vector2(-22,31)],c)
				draw_line(q+Vector2(-26,1),q+Vector2(25,-7),rim,1)
				draw_line(q+Vector2(23,5),q+Vector2(71,18),Color(rim,.74),1)
			8:
				_rect(x-27,y-h,54,h+155,c)
				for j in 5:
					_rect(x-25,y-h+j*16+5,50,2,rim.darkened(.16))
					for k in 5:_rect(x-17+k*8,y-h+j*16+7,2,6,dark.darkened(.21))
			9:
				var q:=p-Vector2(8,h)
				_poly([p+Vector2(-28,115),q,q+Vector2(13,-13),p+Vector2(26,-26),p+Vector2(28,104)],c)
				draw_line(q+Vector2(13,-13),p+Vector2(14,85),rim,3)
			10:
				_rect(x-16,y-h,32,h+150,c)
				_rect(x-24,y-h,48,5,c)
				draw_circle(p-Vector2(0,h),21,c)
				draw_arc(p-Vector2(0,h),14,0,TAU,17,rim,2)
				draw_line(p-Vector2(0,h+47),p-Vector2(0,h+14),rim,2)
			11:
				_rect(x-30,y-h,60,7,c)
				_rect(x-30,y-h,5,h+145,c)
				_rect(x+25,y-h,5,h+145,c)
				for j in 7:
					draw_line(p+Vector2(-21+j*7,-h+7),p+Vector2(-24+j*8,116),rim,1)
