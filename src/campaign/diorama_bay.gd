extends Node2D
## A piece of world scenery, behind rocks, not an exit or a collidable platform.
var zone:=0
var hero:=false
var quiet:=false
var frieze:=false
var span:=100.0
var sky:=Color.WHITE
var mid:=Color.GRAY
var ink:=Color.BLACK
var plate: Texture2D

func face(vertices: PackedVector2Array,tint: Color) -> void:
	draw_colored_polygon(vertices,tint)

func _draw() -> void:
	var w:=roundf(span*(1.0 if hero else .86))
	var h:=roundf(w*(.88 if zone in [1,3,7,9,10] else .75))
	var x:=-w*.5
	var y:=-h-7.0
	var foot:=-7.0
	var beam:=mid.lerp(sky,.39)
	var bed:=ink.lerp(mid,.25)
	if frieze:
		# An interrupted horizontal relief well ABOVE the floor cannot be mistaken
		# for an operable door, even when the model itself is an arch.
		var top:=Vector2(x+5,y+2)
		var floor_y:=-40.0
		var strip:=Rect2(top,Vector2(w-10,maxf(19.0,floor_y-top.y)))
		draw_rect(strip,Color(bed,.82))
		draw_line(top,top+Vector2(strip.size.x*.38,0),Color(beam,.64),1)
		if plate:
			var dims:=plate.get_size()
			dims=(dims*minf((strip.size.x-8)/dims.x,(strip.size.y-2)/dims.y)).round()
			draw_texture_rect(plate,Rect2(Vector2(-dims.x*.5,floor_y-dims.y),dims),false,Color(.82,.84,.87,.94))
		face([Vector2(x+2,floor_y),Vector2(-x-15,floor_y),Vector2(-x-20,floor_y+3),Vector2(x+8,floor_y+3)],bed.lightened(.10))
		return
	# Six-sided recess: dark rear, roof reveal, right return and a ground plane
	# below the silhouette. Nothing protrudes in front of the gameplay plane.
	var outline:=PackedVector2Array([Vector2(x,foot),Vector2(x,y+12),Vector2(x+13,y),Vector2(-x-9,y),Vector2(-x,y+10),Vector2(-x,foot)])
	face(outline,bed.darkened(.38))
	var a:=Vector2(x,y+12);var b:=Vector2(x+13,y);var c:=Vector2(-x-9,y);var d:=Vector2(-x,y+10)
	face([a,b,c,d,d+Vector2(-8,5),c+Vector2(-4,5),b+Vector2(1,5),a+Vector2(5,3)],Color(ink.darkened(.43),.94))
	face([d,Vector2(-x,foot),Vector2(-x-8,foot-6),d+Vector2(-8,5)],ink.lerp(mid,.50))
	face([a,Vector2(x,foot),Vector2(x+6,foot-6),a+Vector2(5,3)],ink.lerp(mid,.21))
	# Tone bottom-up: painted haze behind, never over the 2D actor.
	for i in 4:
		draw_rect(Rect2(x+7,foot-7-h*(.10+i*.032),w-17,h*.035),Color(beam,.07-i*.012))
	if plate:
		var size:=plate.get_size()
		var scale_px:=minf((w-10)/maxf(1,size.x),(h-7)/maxf(1,size.y))
		var dims:=(size*scale_px).round()
		var place:=Rect2(Vector2(-dims.x*.5,foot-5-dims.y),dims)
		draw_texture_rect(plate,place,false,Color(.96,.96,1,.98))
	face([Vector2(x,foot),Vector2(-x,foot),Vector2(-x-9,foot-6),Vector2(x+6,foot-6)],ink.lerp(beam,.38))
	face([Vector2(x+6,foot-5),Vector2(x+21,foot-5),Vector2(x+46,foot),Vector2(x+17,foot)],Color(ink.darkened(.6),.65))
	for i in 4:
		var xx:=x+6+w*(i+.2)*.23
		draw_line(Vector2(xx,foot-5),Vector2(xx+5,foot),Color(ink,.46),1)
	if not quiet:
		var tint:=Color(sky,.095)
		face([b+Vector2(2,4),b+Vector2(12,4),Vector2(x+w*.65,foot-6),Vector2(x+w*.42,foot-6)],tint)
	draw_line(a,b,Color(beam,.68),1)
	draw_line(b,c-Vector2(w*.48,0),Color(sky,.52),1)
	# Small practical lamp and a bracket, not the yellow interaction/door marker.
	# A feathered shaft reaches the recessed wall, never the foreground collision
	# edge or HUD. Vertex colours taper out rather than forming a solid stripe.
	if not quiet:
		var start:=b+Vector2(1,4)
		var end:=Vector2(x+w*.89,foot+4)
		draw_polygon([start,start+Vector2(13,0),end+Vector2(23,0),end-Vector2(9,0)],
			[Color(sky,.22),Color(sky,.10),Color(sky,0),Color(sky,.025)])
	var lamp:=a+Vector2(-1,8)
	draw_rect(Rect2(lamp,Vector2(4,8)),ink)
	draw_rect(Rect2(lamp+Vector2(1,1),Vector2(2,4)),sky.lerp(mid,.28))

