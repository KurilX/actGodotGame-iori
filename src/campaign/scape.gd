extends Node2D
## Screen-space parallax. Terrain and combat stay on the pixel grid.
const Book := preload("res://src/campaign/book.gd")
var stage: Node2D
var sky: Texture2D
var zone: int
var light: Color
var dark: Color
var t := 0.0
var flecks := []
var offset := Vector2.ZERO
var foreground := false

func _ready() -> void:
	zone = stage.zone
	light = stage.light
	dark = stage.dark
	sky = Book.backdrop(zone)
	var rng := RandomNumberGenerator.new()
	rng.seed = zone*112+stage.room
	for i in (33 if foreground else 52):
		flecks.append(Vector3(rng.randf_range(0,500),rng.randf_range(0,300),rng.randf_range(0.24,1)))
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST

func _process(delta: float) -> void:
	t += delta
	offset = stage.eye.get_screen_center_position()-Vector2(240,135)
	queue_redraw()

func _draw() -> void:
	if not foreground:
		var tint: Color = [Color.WHITE,Color("#c8d2fa"),Color("#ffcdab"),Color("#cec1ee")][stage.room]
		var x := -10.0-98.0*clampf(offset.x/(stage.width-480),0,1)
		var y := -9.0-clampf(offset.y*0.3,-8,38)
		draw_texture_rect(sky,Rect2(roundf(x),roundf(y),608,342),false,tint)
		draw_rect(Rect2(0,0,480,270),Color(dark,0.19 if stage.room!=3 else 0.35))
		# Broken shafts of light. Horizontal drift also conveys wind under water.
		for i in 6:
			var u := fposmod(127*i-offset.x*0.18+sin(i*4+t*0.4)*12,680)-65
			var fall := float([78,40,-43,65,80,122,47,-90,62,-45,38,74][zone])
			var ray := PackedVector2Array([Vector2(u,0),Vector2(u+9+i*2,0),Vector2(u+27-fall,230),Vector2(u-fall,230)])
			draw_colored_polygon(ray,Color(light,0.045+0.028*sin(t+i)))
		for i in 16:
			var u := fposmod(i*93-offset.x*0.48,570)-45
			var h := 12+absf(sin(i*14.7+zone))*84
			draw_rect(Rect2(u,263-h,33,h+8),Color(dark,0.30))
			draw_rect(Rect2(u-4,262-h,41,4),Color(dark,0.36))
			for j in 3:
				draw_rect(Rect2(u+7*j+5,269-h,2,3),Color(light,0.45))
		if zone==7 and fmod(t,6.0)<0.11:
			draw_rect(Rect2(0,0,480,270),Color(0.7,0.87,1,0.21))
	else:
		if zone==4:
			var top := 276-offset.y
			draw_rect(Rect2(0,top,480,72),Color(0.11,0.76,0.98,0.19))
			for i in 60:
				draw_line(Vector2(i*8,roundf(top+sin(t*3+i)*2)),Vector2(i*8+7,top),Color(light,0.54),1)
		if zone==2:
			draw_rect(Rect2(0,212,480,58),Color(1,0.19,0,0.06))
	for f in flecks:
		var x_speed: float = [9,6,9,28,4,85,23,130,6,6,1,13][zone]
		var y_speed: float = [12,-9,-43,24,-23,6,20,65,-12,-8,5,-11][zone]
		var pos := Vector2(fposmod(f.x-t*x_speed*f.z+sin(t+f.y)*7-offset.x*(1.2 if foreground else 0.33),500)-10,fposmod(f.y+t*y_speed*f.z-offset.y*0.6,290)-10).round()
		var c := Color(light,(0.43+0.26*sin(t*2+f.x))*f.z)
		match zone:
			0,6:
				draw_rect(Rect2(pos,Vector2(3,1)),Color("#f9a9c8",c.a))
				draw_rect(Rect2(pos+Vector2(1,1),Vector2(2,1)),c)
			4: draw_arc(pos,1.0+f.z*2,0,TAU,8,c,1)
			5,7: draw_line(pos,pos+Vector2(8,-y_speed/13),c,1)
			8: draw_rect(Rect2(pos,Vector2(3,4)),c)
			9,10:
				draw_line(pos-Vector2(0,2),pos+Vector2(0,2),c)
				draw_line(pos-Vector2(1,0),pos+Vector2(1,0),c)
			_: draw_rect(Rect2(pos,Vector2.ONE*(1 if f.z<0.6 else 2)),c)
	if foreground:
		for i in 6:
			draw_rect(Rect2(0,270-i*3,480,i*3),Color(dark,0.11))
			draw_rect(Rect2(0,0,480,i*4),Color(dark,0.12))
