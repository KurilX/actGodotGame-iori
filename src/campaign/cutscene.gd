extends RefCounted
## A small in-engine storyboard: no video decoder, network or alternate story file.
## Keep the level editor's text as the single source of truth.
const Book := preload("res://src/campaign/book.gd")
const HERO := preload("res://art/thread/cutscene_ori_idle.png")
const GAIN := preload("res://art/thread/cutscene_ori_gain.png")
const Paper := preload("res://src/ui/journal_style.gd")
const CREAM := Color("#fff2d8")
const RULES := ["沿银线向右走，找回两枚丝结。","荧光菌伞能把你弹向高处。","火口亮起时，跳离红框。","冰面湿滑，提前松开方向键。","浮力让跳跃更高、停留更久。","沙地会拖慢脚步，在空中冲刺。","荆棘会刺穿地面。留意警告。","乘上风柱，借风滑翔。","书页焚烧前，地面会亮起。","远离晶簇的喷发范围。","星轨落下时，用闪避穿过。","织机的线会送你去见她。"]
var shots: Array = []
var index := 0
var elapsed := 0.0
var zone := 0
var sky: Texture2D
var lord: Texture2D
var light: Color
var dark: Color

func start(kind: String, area: int, full: bool) -> void:
	zone = area
	var z := Book.zone(zone)
	sky = Book.backdrop(zone)
	lord = Book.texture(zone,3)
	light = Color(z.palette[0])
	dark = Color(z.palette[2])
	index = 0
	elapsed = 0.0
	match kind:
		"story": shots = [
			["land", "%02d / %s"%[zone+1,z.name], z.intro],
			["path", z.rooms[0]+"   /   "+z.rooms[1], RULES[zone]]]
		"duel_intro": shots = [
			["gate", z.rooms[3], "两道金印落下，最后一扇门向内打开。"],
			["lord", z.boss, "蓝弹可挥刀弹反，红弹需闪避。"]]
		"victory": shots = [
			["release", z.boss+"   /   解结", z.outro],
			["gift", "针法   /   "+str(z.name), Book.REWARDS[zone]]]
		"memory": shots = [
			["memory", "记忆绣片   /   "+str(z.rooms[2]), z.memory]]
		"ending":
			if full: shots = [
				["weave", "十二片记忆", "姐妹把十二段记忆缝成一扇门。"],
				["home", "双针同归", "门后，母亲的灯还亮着。她们终于一起回家。"]]
			else: shots = [
				["dawn", "最后一针", "天亮了。织的掌心，还留着一截温热的红线。"],
				["alone", "晨光入城", "回访试炼，集齐十二片记忆后再走过最后的门。"]]
		_: shots = []

func duration() -> float:
	return maxf(3.4, 1.6 + str(shots[index][2]).length()*0.135)

func advance() -> bool:
	if index+1>=shots.size(): return true
	index += 1
	elapsed = 0.0
	return false

func tick(delta: float) -> bool:
	elapsed += delta
	if elapsed>=duration(): return advance()
	return false

func caption() -> String: return str(shots[index][2])
func heading() -> String: return str(shots[index][1])

func paint(c: Control,box: Rect2) -> void:
	# The same moving storyboard, composed into the notebook's left illustration.
	var shot := str(shots[index][0])
	var u := clampf(elapsed/duration(),0,1)
	var eased := smoothstep(0.0,1.0,u)
	var tint := Color(dark,0.18 if shot in ["lord","release","gift","memory","weave","home","alone"] else 0.075)
	Paper.paint_cover(c,sky,box,Vector2(0.24+eased*0.28,0.12))
	c.draw_rect(box,tint)
	c.draw_set_transform(box.position)
	var w := box.size.x
	var h := box.size.y
	var floor_y := h-15
	c.draw_colored_polygon(PackedVector2Array([Vector2(0,floor_y-3),Vector2(w*.22,floor_y-8),Vector2(w*.44,floor_y-2),Vector2(w*.72,floor_y-5),Vector2(w,floor_y-10),Vector2(w,h),Vector2(0,h)]),Color(dark,0.85))
	for i in 18:
		var x := fposmod(i*59+zone*29+elapsed*(4+i%5),w-4)+2
		var y := fposmod(i*37+sin(elapsed+i)*4,h-43)+18
		c.draw_rect(Rect2(x,y,2 if i%5==0 else 1,1),Color(light,0.28+0.17*sin(elapsed+i)))
	match shot:
		"land","path":
			var foot := Vector2(43+roundf(eased*32),floor_y)
			var knot := Vector2(w-54,96 if shot=="path" else 76)
			_figure(c,HERO,foot,58)
			_thread(c,foot-Vector2(-12,21),knot,u,light)
			_knot(c,knot,7,light)
		"gate","lord","release":
			var foot := Vector2(w-95-roundf(11*eased),floor_y)
			var height := 103.0 if shot=="gate" else 124.0
			var modulate := Color(dark.lerp(light,0.2),1) if shot=="gate" else Color(1,1,1,1-eased*0.72 if shot=="release" else 1.0)
			_figure(c,lord,foot,height,modulate)
			_figure(c,HERO,Vector2(62,floor_y),58)
			if shot=="gate":
				for side in [-1,1]:
					var x: float = foot.x+side*(38+9*eased)
					c.draw_line(Vector2(x,floor_y),Vector2(x,57),light,2)
					c.draw_line(Vector2(x,57),Vector2(foot.x+side*8,38),light,2)
			if shot=="release": _thread(c,foot-Vector2(0,58),Vector2(72,floor_y-30),u,light)
		"gift","memory":
			_figure(c,GAIN,Vector2(w*0.43,floor_y),84)
			var at := Vector2(w*0.60,96+roundf(-12*sin(u*PI)))
			_knot(c,at,9+eased*4,light)
			_thread(c,Vector2(w*0.44,floor_y-42),at,u,light)
			for i in 3: c.draw_arc(at,16+i*6+eased*7,-PI/2,-PI/2+TAU*clampf(u*2-i*0.08,0.01,1),40,Color(light,0.51-i*0.12),1)
		_:
			var full := shot in ["weave","home"]
			var gate := Vector2(w*0.65,89)
			var glow := Color("#ffd69c") if full else Color("#f6b5ac")
			for i in 5: c.draw_circle(gate,25+i*6,Color(glow,0.045))
			for i in (12 if full else 5):
				var knot := gate+Vector2.UP.rotated(TAU*i/12)*44.0
				_knot(c,knot,3.0,glow)
				if full: c.draw_line(knot,gate+Vector2.UP.rotated(TAU*(i+5)/12)*44,Color(glow,0.16+u*0.37),1)
			c.draw_arc(gate,37,-PI/2,-PI/2+TAU*(1 if full else 0.74),48,glow,2)
			_figure(c,HERO,Vector2(64+roundf(24*eased),floor_y),66)
			if full: _figure(c,lord,Vector2(w*0.73,floor_y),77,Color(1,0.92,0.76,0.85))
			_thread(c,Vector2(75+24*eased,floor_y-27),gate,u,glow)
	if elapsed<0.18: c.draw_rect(Rect2(0,0,w,h),Color(dark,0.48*(1-elapsed/0.18)))
	c.draw_set_transform(Vector2.ZERO)

func _figure(c: Control,tex: Texture2D,foot: Vector2,height: float,modulate := Color.WHITE) -> void:
	var sz := (tex.get_size()*(height/tex.get_height())).round()
	c.draw_texture_rect(tex,Rect2((foot-Vector2(sz.x/2,sz.y)).round(),sz),false,modulate)

func _thread(c: Control,a: Vector2,b: Vector2,u: float,col: Color) -> void:
	var last := a
	for i in range(1,21):
		var t := i/20.0*clampf(0.12+u*2.2,0,1)
		var p := a.lerp(b,t)+Vector2(0,sin(t*PI)*(8+4*sin(elapsed*2+t*3)))
		c.draw_line(last.round(),p.round(),Color(col,0.85),1)
		last = p

func _knot(c: Control,p: Vector2,r: float,col: Color) -> void:
	var pts := PackedVector2Array([p-Vector2(0,r),p+Vector2(r*0.65,0),p+Vector2(0,r),p-Vector2(r*0.65,0),p-Vector2(0,r)])
	c.draw_polyline(pts,col,2)
	c.draw_circle(p,2,CREAM)
