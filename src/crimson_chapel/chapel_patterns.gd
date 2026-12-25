extends RefCounted
## Authored primitives use precisely the positions rendered. Only the bright active glyphs hurt.
const Telegraph := Color("#eca88d")
const Red := Color("#f55a70")
const Faded := Color("#f58d796c")
static func paint(b, m: Array, s: float, u: float) -> void:
	var kind:=str(m[5])
	if kind in ["slash","reverse","air","thrust"]:
		var segment:Array=b.blade_axis(b.frame)
		if segment.is_empty(): return
		if s<0: b.ink.line_hint(segment[0],b.blade_axis(int(b.DB.SETS[b.move][2]))[1],Faded,true)
		elif u>=.20 and u<.87:
			b.strike(segment[0],segment[1],4.0,0)
			if kind!="thrust":
				b.ink.stamp("crescent",segment[0],u,.50,(segment[1]-segment[0]).angle(),(1-u)*.47)
				if u<.33:
					var prev:Array=b.blade_axis(int(b.DB.SETS[b.move][1]))
					if not prev.is_empty(): b.strike(prev[1],segment[1],3.5,0)
		return
	if kind == "sigil":
		for x in [57,140,225,311,401]: marker(b,b.room_point(x,218),9)
	elif kind == "mirrorpre":
		for v in [Vector2(49,87),Vector2(143,61),Vector2(345,61),Vector2(430,93)]:
			b.ink.stamp("mirror",b.room_point(v.x,v.y),.3,.66,0,.72)
	elif kind == "bank":
		for i in 6: b.ink.stamp("knife",b.position+Vector2(-b.facing*(21+i%3*14),-67+2*i),.42,.71,(PI if b.facing<0 else 0.0),.55)
	elif kind == "knife": knives(b,m,s)
	elif kind in ["pillar","star"]: impacts(b,m,s,kind=="pillar")
	elif kind == "mirror": mirrors(b,m,s)
	elif kind in ["crack","burst","moon"]: waves(b,m,s,kind)

static func marker(b, at:Vector2, radius:float) -> void:
	b.ink.line_hint(at-Vector2(radius,1),at+Vector2(radius,-1),Telegraph)
	for sign_x in [-1,1]:
		b.ink.line_hint(at+Vector2(radius*sign_x,-7),at+Vector2(radius*sign_x,-1),Telegraph)

static func knives(b,m:Array,s:float) -> void:
	var n:=int(m[6]);var interval:=float(m[7]);var mode:=int(m[8])
	if b.phase==1 and b.move=="knifeSeq": n=6
	if b.phase==1 and b.move!="knifeSeq": n=5
	for i in n:
		var start:Vector2=b.position+Vector2(-b.facing*(25+15*(i%3)),-86+9*i)
		var launch:float=.18 if mode==2 else (.15 if i<3 else .45) if mode==1 else .12+i*interval
		var id:=0 if mode==2 else i
		var aim:Vector2=b.target_at()+Vector2(0,-23)
		if s>=launch-.20 and not b.locked.has(id): b.locked[id]=aim
		aim=b.locked.get(id,aim)
		if mode==2: aim+=Vector2((i-(n-1)*.5)*16, -10 if i%2==0 else 10)
		if mode==1: aim.x += (i%3-1)*12
		var vel:Vector2=start.direction_to(aim)
		if vel==Vector2.ZERO: vel=Vector2(b.facing,0)
		if s<launch:
			b.ink.stamp("knife",start,.51,.64,vel.angle(),.92 if b.locked.has(id) else .54)
			if b.locked.has(id): b.ink.line_hint(start,aim,Faded,true)
		else:
			var at:=start+vel*(s-launch)*(356.0 if mode==2 else 311.0)
			if not b.arena.grow(4).has_point(at): continue
			b.ink.stamp("knife",at,.48,.67,vel.angle())
			b.ink.line_hint(at-vel*18,at,Red,false,2.0)
			b.strike(at-vel*16,at+vel*10,3.0,i)

static func impacts(b,m:Array,s:float,column:bool) -> void:
	var mode:=int(m[8]);var n:=int(m[6])
	var xs:Array=([51,109,177,315,383,445] if mode==2 else [427,368,315,248,179,115,63] if mode==1 else [51,111,173,234,296,357,427])
	if not column and mode==2: xs=[57,115,370,431]
	for i in mini(n,xs.size()):
		var at:Vector2=b.room_point(float(xs[i]),218)
		var t:=s-(.09 if column else .24)-i*float(m[7])
		if t<0:
			marker(b,at,11.0 if column else 19.0)
			if column: b.ink.line_hint(at+Vector2(0,-161),at-Vector2(0,6),Faded,true)
			elif t>-.25: b.ink.stamp("dart",at+Vector2(0,lerpf(-145,-9,1+t/.25)),.66,.85,PI*.5)
		else:
			if t<(.30 if column else .20):
				if column:
					b.ink.stamp("pillar",at,t/.30,.91)
					b.strike(at+Vector2(0,-157),at-Vector2(0,2),9,i)
				else: b.strike(at-Vector2(0,13),at-Vector2(0,13),19,i)
			if t<.49: b.ink.stamp("burst",at,t/.49,.40 if column else .81,0,.56 if column else .94)

static func mirrors(b,m:Array,s:float) -> void:
	var mode:=int(m[8])
	var xs=[48,121,356,434]
	var ys=[153,177,184,169] if mode==1 else [76,58,70,97]
	for i in 4:
		var a:Vector2=b.room_point(xs[i],ys[i])
		var v:Vector2=b.room_point(273+i*44 if i<2 else 92+(i-2)*40,206 if mode==1 else (119 if i%2==0 else 210) if mode==2 else 166)
		var t:=s-.1-i*float(m[7])
		b.ink.stamp("mirror",a,.6,.63,0,.62)
		if t<0: b.ink.line_hint(a,v,Faded,true)
		elif t/.66<1.24:
			var at:=a.lerp(v,t/.66);var tail:=a.lerp(v,maxf(0,t/.66-.14))
			b.ink.line_hint(tail,at,Red,false,3)
			b.ink.stamp("dart",at,t/.66,1,(v-a).angle())
			b.strike(tail,at,4,i)

static func waves(b,m:Array,s:float,kind:String) -> void:
	var moon:=kind=="moon"
	var n:=int(m[6]) if moon else 1
	for i in n:
		var high:=moon and (int(m[8])==1 or (int(m[8])==2 and i==1))
		var h:=74 if high else 17 if moon else 10
		var dir:float=(-1.0 if b.choice==0 else 1.0) if moon else float(b.facing)
		var start:Vector2=b.room_point((478.0 if dir<0 else 2.0),218-h) if moon else Vector2(b.position.x,b.arena.end.y-h)
		var t:=s-.08-(i*float(m[7]) if moon else 0.0)
		if t<0:
			b.ink.line_hint(start,start+Vector2(dir*(b.arena.size.x-10 if moon else 85),0),Faded,true)
			continue
		var at:=start+Vector2(dir*t*(380.0 if moon else 194.0),0)
		if not b.arena.grow(8).has_point(at): continue
		var rot:=PI if dir<0 else 0.0
		if moon:
			b.ink.stamp("dart",at,.5,1,rot)
			b.strike(at-Vector2(dir*12,0),at+Vector2(dir*16,0),6,i)
		elif kind=="crack" and t<.46:
			b.ink.stamp("ground",at-Vector2(dir*25,-h),t/.46,1,rot)
			b.strike(at-Vector2(dir*20,0),at+Vector2(dir*25,0),6,i)
		elif kind=="burst" and t<.28:
			b.ink.stamp("burst",at+Vector2(0,h),t/.28,.75)
			b.strike(at-Vector2(0,4),at-Vector2(0,4),18,i)
