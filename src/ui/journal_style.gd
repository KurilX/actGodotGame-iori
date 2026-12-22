extends RefCounted
## Shared scuffed paper, binding and red-thread details for the menu and story.
const INK := Color("#362923")
const MUTED := Color("#61483b")
const RULING := Color("#a99270")
const RED := Color("#873b40")
const THREAD := Color("#b65b54")
const PAPER := Color("#e9ddbf")
const SHEET := Color("#f7eed9")
const CREAM := Color("#fff4dd")
const FACE := preload("res://art/thread/cutscene_ori_idle.png")
const FACE_REGION := Rect2(88,100,128,128)

static func page(c: Control, size: Vector2) -> void:
	c.draw_rect(Rect2(Vector2.ZERO,size),PAPER)
	for y in range(0,ceili(size.y),4):
		var ramp := float(y)/maxf(size.y,1)
		c.draw_rect(Rect2(0,y,size.x,4),Color("#b99f77",0.10*ramp+0.02))
		c.draw_line(Vector2(11,y),Vector2(size.x,y),Color("#806149",0.09),1)
	c.draw_rect(Rect2(0,0,9,size.y),Color("#745750"))
	c.draw_rect(Rect2(9,0,2,size.y),Color("#845d46",0.55))
	for y in range(8,ceili(size.y),11):
		c.draw_line(Vector2(2,y+3),Vector2(7,y-3),Color("#e2c68d",0.75),1)
		c.draw_circle(Vector2(2,y+3),1,INK)
		c.draw_circle(Vector2(7,y-3),1,INK)
	var x := size.x-38
	c.draw_colored_polygon(PackedVector2Array([Vector2(x,0),Vector2(x+13,0),Vector2(x+13,32),Vector2(x+6.5,26),Vector2(x,32)]),RED)
	c.draw_line(Vector2(x+2,0),Vector2(x+2,23),Color("#d7927b",0.85),1)

static func label(c: Control,font: Font,s: String,pos: Vector2,px: int,col := INK,width := -1.0,align := HORIZONTAL_ALIGNMENT_LEFT) -> void:
	c.draw_string(font,pos,s,align,width,px,col)

static func center(c: Control,font: Font,s: String,rect: Rect2,px: int,col := INK) -> void:
	var baseline := rect.get_center().y + (font.get_ascent(px)-font.get_descent(px))/2
	label(c,font,s,Vector2(rect.position.x,roundf(baseline)),px,col,rect.size.x,HORIZONTAL_ALIGNMENT_CENTER)

static func lines(c: Control,font: Font,s: String,pos: Vector2,max_width: float,px: int,leading: int,col := INK) -> void:
	# Workbench values can be up to 33 characters. Wrap by measured glyph width.
	var line := ""
	var y := pos.y
	var clause := 0
	for i in s.length():
		var ch := s.substr(i,1)
		var after := s.substr(i+1,1)
		var old_width := font.get_string_size(line+ch,HORIZONTAL_ALIGNMENT_LEFT,-1,px).x
		var avoid := after != "" and "，。！？；、）」》".contains(after)
		var guard_width := font.get_string_size(line+ch+after,HORIZONTAL_ALIGNMENT_LEFT,-1,px).x
		if not line.is_empty() and (old_width>max_width or (avoid and guard_width>max_width)):
			var stop := clause if clause>=6 else line.length()
			label(c,font,line.left(stop),Vector2(pos.x,y),px,col)
			line = line.substr(stop)
			clause = 0
			y += leading
		line += ch
		if "，。！？；".contains(ch): clause = line.length()
	if not line.is_empty():
		label(c,font,line,Vector2(pos.x,y),px,col)

static func paint_cover(c: Control,texture: Texture2D,box: Rect2,focus := Vector2(0.5,0.5)) -> void:
	var src := Rect2(Vector2.ZERO,texture.get_size())
	if texture is AtlasTexture:
		src = texture.region
		texture = texture.atlas
	var ratio := box.size.x/box.size.y
	var cut := src.size
	if src.size.x/src.size.y>ratio: cut.x = src.size.y*ratio
	else: cut.y = src.size.x/ratio
	c.draw_texture_rect_region(texture,box,Rect2(src.position+(src.size-cut)*focus,cut))

static func card(c: Control,box: Rect2) -> void:
	c.draw_rect(Rect2(box.position+Vector2(1,3),box.size),Color("#6a4b36",0.26))
	c.draw_rect(box,SHEET)
	c.draw_rect(box,Color("#927453",0.6),false,1)

static func tape(c: Control,x: float,y: float) -> void:
	c.draw_colored_polygon(PackedVector2Array([Vector2(x,y+2),Vector2(x+38,y),Vector2(x+39,y+10),Vector2(x-1,y+12)]),Color("#d3b67b",0.78))
	for i in range(1,38,3):
		c.draw_line(Vector2(x+i,y+2),Vector2(x+i-3,y+10),Color("#f4d9a6",0.52),1)

static func diamond(c: Control,pos: Vector2,size: float,col: Color) -> void:
	c.draw_colored_polygon(PackedVector2Array([pos+Vector2(-size,0),pos+Vector2(0,-size),pos+Vector2(size,0),pos+Vector2(0,size)]),col)

static func portrait(c: Control,box: Rect2) -> void:
	c.draw_rect(box,Color("#d3c0a3"))
	c.draw_texture_rect_region(FACE,box.grow(-1),FACE_REGION)
	c.draw_rect(box,Color("#947261"),false,1)

static func action(c: Control,font: Font,box: Rect2,label_text: String,active := false,enabled := true) -> void:
	var border := RED if active else Color("#9e7c61") if enabled else Color("#b9a989")
	c.draw_rect(box,RED if active else SHEET if enabled else Color("#e7d8bb"))
	c.draw_rect(box,border,false,1)
	center(c,font,label_text,box,11,CREAM if active else INK if enabled else Color("#776b58"))
	if active and box.size.x>=60:
		diamond(c,Vector2(box.position.x+6,box.get_center().y),2,CREAM)
