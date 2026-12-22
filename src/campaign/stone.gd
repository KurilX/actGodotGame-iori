extends Node2D
## Cached draw commands for walkable surfaces. Collision uses the same rectangles.
const TILES := preload("res://art/thread/tiles.png")
const EDGES := [0,112,215,321,430,529,628,729,828,939,1040,1145,1254]
var stage: Node2D
var rng := RandomNumberGenerator.new()
var dark: Color
var mid: Color
var light: Color

func block(x: float,y: float,w: float,h: float,c: Color) -> void:
	draw_rect(Rect2(roundf(x),roundf(y),roundf(w),roundf(h)),c)

func _draw() -> void:
	rng.seed = 3707+stage.zone*7+stage.room
	dark = stage.dark
	mid = stage.mid
	light = stage.light
	for r in stage.tiles:
		var a: int = r.position.x
		var b: int = r.position.y
		var width: int = r.size.x
		var h: int = r.size.y
		var ledge := h<12
		block(a,b,width,h,dark.darkened(0.32))
		if not ledge:
			var top: int = EDGES[stage.zone]+4
			var slice_h: int = EDGES[stage.zone+1]-top-5
			for i in range(0,width,528):
				var span := mini(width-i,528)
				var dx := clampi(posmod(a+i,528),0,528-span)
				var rect := Rect2(a+i,b+2,span,45)
				draw_texture_rect_region(TILES,rect,Rect2(dx*2.37,top,span*2.37,slice_h))
				for j in 9:
					block(a+i,b+3+j*5,span,5,Color(dark,0.16+0.081*j))
		block(a,b,width,5,mid)
		block(a,b,width,2,light.lerp(Color.WHITE,0.22))
		block(a,b+4,width,1,dark)
		for i in range(3,width-2,5):
			block(a+i,b+2,3,1,light.darkened(rng.randf_range(0.2,0.54)))
			if ledge:
				if i%2: block(a+i,b+5,1,4,light)
				continue
			if rng.randf()<0.59:
				_growth(a+i,b)
		if ledge:
			for i in [a+1,a+width-4]:
				block(i-1,b-2,5,6,dark)
				block(i,b-1,3,4,light)

func _growth(x: int,y: int) -> void:
	var h := rng.randi_range(3,14)
	match stage.zone:
		0,6,1:
			for k in 3:
				var v := Vector2(x+rng.randi_range(-5,5),y-rng.randi_range(2,h))
				draw_line(Vector2(x,y),v,mid.lightened(0.13),2)
			if rng.randf()<0.33:
				block(x,y-h,1,h,mid)
				if stage.zone==1:
					block(x-4,y-h,9,3,mid)
					block(x-2,y-h-2,5,3,light)
					block(x+2,y-h,1,1,Color.WHITE)
				else:
					block(x-2,y-h-1,5,3,light)
					block(x-1,y-h-2,3,5,light)
					block(x,y-h,1,1,Color.WHITE)
		2,7,8,10,11:
			block(x-1,y-h,3,h,dark)
			block(x,y-h,1,h,mid)
			if h>10:
				block(x-2,y-h,5,2,mid)
				block(x-1,y-h-3,3,3,light)
		3,9:
			var poly := PackedVector2Array([Vector2(x-3,y),Vector2(x+2,y-h),Vector2(x+4,y)])
			draw_colored_polygon(poly,mid)
			draw_line(poly[0],poly[1],light,1)
		4:
			for k in h:
				block(x+sin(k*0.6)*2,y-k,2,1,mid.lightened(0.16))
		5:
			block(x-3,y-2,8,3,mid)
			block(x-2,y-3,4,1,light)
