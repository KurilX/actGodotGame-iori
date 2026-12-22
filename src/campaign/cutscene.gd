extends RefCounted
## A small in-engine storyboard: no video decoder, network or alternate story file.
## Keep the level editor's text as the single source of truth.
const Book := preload("res://src/campaign/book.gd")
const HERO := preload("res://art/thread/cutscene_ori_idle.png")
const GAIN := preload("res://art/thread/cutscene_ori_gain.png")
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

func paint(c: Control) -> void:
	var shot := str(shots[index][0])
	var u := clampf(elapsed/duration(),0,1)
	var ease_u := smoothstep(0.0,1.0,u)
	var near_shot := shot in ["lord","release","gift","memory","weave","home","alone"]
	var drift := roundf(lerpf(24.0,-16.0,ease_u)*(1 if index%2==0 else -1))
	var wide := 565 if near_shot else 552
	c.draw_texture_rect(sky,Rect2(-42+drift,-36 if near_shot else -20,wide,276),false)
	c.draw_rect(Rect2(0,0,480,270),Color(dark,0.38 if near_shot else 0.19))
	var floor_y := 166
	c.draw_colored_polygon(PackedVector2Array([Vector2(0,164),Vector2(72,157),Vector2(160,164),Vector2(258,158),Vector2(335,163),Vector2(480,153),Vector2(480,200),Vector2(0,200)]),Color(dark,0.87))
	for i in 28:
		var x := fposmod(i*59+zone*29+elapsed*(4+i%5),480)
		var y := fposmod(i*37+sin(elapsed+i)*4,136)+23
		c.draw_rect(Rect2(x,y,2 if i%5==0 else 1,1),Color(light,0.3+0.18*sin(elapsed+i)))
	match shot:
		"land","path":
			_figure(c,HERO,Vector2(76+roundf(ease_u*44),floor_y),63)
			_thread(c,Vector2(96+ease_u*44,140),Vector2(409,86 if shot=="path" else 71),u,light)
			_knot(c,Vector2(409,86 if shot=="path" else 71),8,light)
		"gate","lord","release":
			var foot := Vector2(342-roundf(12*ease_u),floor_y)
			var h := 112.0 if shot=="gate" else 132.0
			var color := Color(dark.lerp(light,0.2),1) if shot=="gate" else Color(1,1,1,1-ease_u*0.72 if shot=="release" else 1.0)
			_figure(c,lord,foot,h,color)
			_figure(c,HERO,Vector2(119,floor_y),57)
			if shot=="gate":
				for side in [-1,1]:
					var x: float = foot.x+side*(56+11*ease_u)
					c.draw_line(Vector2(x,floor_y),Vector2(x,55),light,2)
					c.draw_line(Vector2(x,55),Vector2(foot.x+side*8,30),light,2)
			if shot=="release": _thread(c,foot-Vector2(0,58),Vector2(132,124),u,light)
		"gift","memory":
			_figure(c,GAIN,Vector2(204,floor_y),87)
			var at := Vector2(269,73+roundf(sin(u*PI)*-14))
			_knot(c,at,10+ease_u*4,light)
			_thread(c,Vector2(211,126),at,u,light)
			for i in 3: c.draw_arc(at,18+i*6+ease_u*8,-PI/2,-PI/2+TAU*clampf(u*2-i*0.08,0.01,1),40,Color(light,0.51-i*0.12),1)
		_:
			var full := shot in ["weave","home"]
			var gate := Vector2(322,94)
			var glow := Color("#ffd69c") if full else Color("#f6b5ac")
			for i in 5: c.draw_circle(gate,32+i*7,Color(glow,0.045))
			for i in (12 if full else 5):
				var knot := gate+Vector2.UP.rotated(TAU*i/12)*49.0
				_knot(c,knot,3.0,glow)
				if full: c.draw_line(knot,gate+Vector2.UP.rotated(TAU*(i+5)/12)*49,Color(glow,0.16+u*0.37),1)
			c.draw_arc(gate,42,-PI/2,-PI/2+TAU*(1 if full else 0.74),48,glow,2)
			_figure(c,HERO,Vector2(142+roundf(34*ease_u),floor_y),66)
			if full: _figure(c,lord,Vector2(338,floor_y),87,Color(1,0.92,0.76,0.85))
			_thread(c,Vector2(151+34*ease_u,138),gate,u,glow)
	# Permanent matte behind text, independent of the brightness of the chapter.
	c.draw_rect(Rect2(0,0,480,19),Color("#0b1020"))
	c.draw_rect(Rect2(0,181,480,89),Color("#0b1020"))
	c.draw_rect(Rect2(0,181,480,1),Color(light,0.7))
	# One gentle shutter on each cut, no white flash.
	if elapsed<0.18: c.draw_rect(Rect2(0,19,480,162),Color(dark,0.65*(1-elapsed/0.18)))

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
