extends RefCounted
## Forged-copper gameplay UI, 480 × 270 logical pixels. No input or game-state ownership.
const VOID := Color("#100f13")
const COAL := Color("#211f20")
const PANEL := Color("#292727")
const ACTIVE := Color("#46352a")
const EDGE := Color("#be9563")
const GOLD := Color("#f5b65b")
const CREAM := Color("#fff2d4")
const DIM := Color("#cbb9a9")
const LOCKED := Color("#ffc7b9")
const OPEN := Color("#bce6c8")
const HEALTH := Color("#f2818b")
const GRID := Color("#59483b")

static func plate(c: CanvasItem, area: Rect2, fill := COAL, edge := EDGE, bevel := 6.0) -> void:
	var a := area.position
	var b := area.end
	var k := minf(bevel,minf(area.size.x,area.size.y)*.5)
	var pts := PackedVector2Array([a,Vector2(b.x-k,a.y),Vector2(b.x,a.y+k),b,Vector2(a.x+k,b.y),Vector2(a.x,b.y-k)])
	c.draw_colored_polygon(pts,fill)
	pts.append(a)
	c.draw_polyline(pts,edge,1.0)

static func label(c: CanvasItem,f: Font,s: String,x: float,y: float,n := 11,ink := CREAM,w := -1.0,right := false) -> void:
	var align := HORIZONTAL_ALIGNMENT_RIGHT if right else HORIZONTAL_ALIGNMENT_CENTER if w>0.0 else HORIZONTAL_ALIGNMENT_LEFT
	c.draw_string(f,Vector2(x,y),s,align,w,n,ink)

static func button(c: CanvasItem,f: Font,area: Rect2,s: String,focused: bool,enabled := true,n := 11) -> void:
	plate(c,area,ACTIVE if focused else COAL,GOLD if focused else EDGE if enabled else GRID,4.0)
	if focused: c.draw_rect(Rect2(area.position+Vector2(3,4),Vector2(2,area.size.y-8)),GOLD)
	label(c,f,s,area.position.x,area.get_center().y+4,n,CREAM if enabled else DIM,area.size.x)

static func meter(c: CanvasItem,area: Rect2,fraction: float,tint: Color,sections := 1) -> void:
	c.draw_rect(area,VOID)
	var inner := area.grow(-1)
	inner.size.x = roundf(inner.size.x*clampf(fraction,0,1))
	if inner.size.x>0.0: c.draw_rect(inner,tint)
	c.draw_rect(area,EDGE,false,1)
	for i in range(1,sections):
		var x := floorf(area.position.x+area.size.x*i/sections)
		c.draw_rect(Rect2(x,area.position.y,1,area.size.y),COAL)

static func life(c: CanvasItem,f: Font,hearts: int,maximum: int,dash: float) -> void:
	plate(c,Rect2(6,6,123,30))
	label(c,f,"生命",13,18,9)
	var stride := minf(11.0,51.0/maxi(1,maximum))
	for i in maximum:
		var x := 43+i*stride
		var w := minf(4.0,(stride-1)*.5)
		var seal := PackedVector2Array([Vector2(x-w,11),Vector2(x+w,11),Vector2(x+w*.74,17),Vector2(x,20),Vector2(x-w*.74,17)])
		if i<hearts: c.draw_colored_polygon(seal,GOLD)
		seal.append(seal[0])
		c.draw_polyline(seal,CREAM if i<hearts else DIM,.8)
		if i>=hearts: c.draw_line(Vector2(x-w*.4,17),Vector2(x+w*.4,13),DIM,.8)
	label(c,f,"%d/%d"%[hearts,maximum],92,18,9,CREAM,28,true)
	label(c,f,"闪避",13,30,9)
	meter(c,Rect2(37,25,55,5),dash,GOLD)
	label(c,f,"%d%%"%roundi(dash*100.0),93,30,9,CREAM,27,true)

static func boss(c: CanvasItem,f: Font,who: String,hp: float,phase: int,alert: String,danger: bool) -> void:
	plate(c,Rect2(135,6,247,24))
	label(c,f,who,144,17,11)
	label(c,f,"%s/III · %d%%"%[["I","II","III"][clampi(phase-1,0,2)],roundi(hp*100)],294,17,9,CREAM,75,true)
	meter(c,Rect2(144,21,225,5),hp,HEALTH,3)
	if alert.is_empty(): return
	plate(c,Rect2(185,34,161,15),ACTIVE,GOLD if danger else EDGE,7.0)
	if danger:
		var center := Vector2(196,41)
		var points := PackedVector2Array([center+Vector2(0,-4),center+Vector2(4,4),center+Vector2(-4,4),center+Vector2(0,-4)])
		c.draw_polyline(points,GOLD,1)
		c.draw_line(center-Vector2(0,1.5),center+Vector2(0,1.2),GOLD,1)
	else:
		var center := Vector2(196,41)
		c.draw_polyline(PackedVector2Array([center+Vector2(0,-3),center+Vector2(3,0),center+Vector2(0,3),center+Vector2(-3,0),center+Vector2(0,-3)]),OPEN,1)
	label(c,f,alert,201,45,10,CREAM,137)

static func combo(c: CanvasItem,f: Font,rank: String,segments: int,progress: float,pulse: float,tint: Color) -> void:
	var rect := Rect2(6,73,61,35)
	plate(c,rect,COAL,EDGE.lerp(GOLD,pulse))
	label(c,f,"连段",13,84,9,DIM)
	label(c,f,rank,13,100,15,tint)
	label(c,f,"%d段"%segments,32,99,10,CREAM,28,true)
	meter(c,Rect2(13,103,47,3),progress,tint)
