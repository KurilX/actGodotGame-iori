extends Node2D
## A piece of world scenery, behind rocks, not an exit or a collidable platform.
var zone:=0
var hero:=false
var quiet:=false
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
	var lamp:=a+Vector2(-1,8)
	draw_rect(Rect2(lamp,Vector2(4,8)),ink)
	draw_rect(Rect2(lamp+Vector2(1,1),Vector2(2,4)),sky.lerp(mid,.28))

