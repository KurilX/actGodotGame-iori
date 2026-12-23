extends SceneTree
## Checks both decoded atlas planes and live presentation wiring. No timing or
## combat data is supplied by the plates; the existing fight suite covers play.
const FX := preload("res://src/world/combat_loom.gd")
var n := 0
var bad := 0
func check(ok: bool,msg: String) -> void:
	n+=1
	if not ok: bad+=1; printerr("FAIL ",msg)
func _initialize() -> void: run.call_deferred()
func run() -> void:
	var color: Image=FX.COLOR.get_image()
	var light: Image=FX.LIGHT.get_image()
	if color==null or light==null: printerr("Missing atlas plane"); quit(1); return
	check(color.get_size()==Vector2i(FX.CELL*FX.FRAMES,FX.CELL*FX.ROWS.size()),"plate dimensions")
	check(color.get_size()==light.get_size(),"registered light mask")
	var previous := {}
	for r in FX.ROWS.size():
		for col in FX.FRAMES:
			var x0 := col*FX.CELL
			var y0 := r*FX.CELL
			var painted := 0
			var lit := 0
			var outside := 0
			var gutter := 0
			var mark := PackedByteArray()
			for y in FX.CELL:
				for x in FX.CELL:
					var c := color.get_pixel(x+x0,y+y0)
					var l := light.get_pixel(x+x0,y+y0)
					if c.a>.001:
						painted+=1
						if x==0 or y==0 or x==FX.CELL-1 or y==FX.CELL-1: gutter+=1
					if l.a>.001:
						lit+=1
						if c.a<.001: outside+=1
					mark.append(1 if c.a>.001 else 0)
			check(painted>0 and painted<480 and outside==0 and gutter==0,"bounded transparent ink "+str(r)+":"+str(col))
			check(lit<=painted/2,"emission does not replace ink")
			if col==3:
				var shape := hash(mark)
				check(not previous.has(shape),"unique silhouette: "+FX.ROWS[r])
				previous[shape]=true
	var game=preload("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game); game.preview=true
	for z in 12:
		game._campaign_room(z,3)
		var room=game._room
		var p=room.player
		var b=room.boss
		check(b.gesture.light_plate!=null and room.feedback.highlights!=null,"two bounded layers")
		for move in ["突","跃","震","波","扇","扫","绝"]:
			b._start_move(move)
			check(b._area().has_area() and b.beat==b.Beat.TELL,"live tell "+str(z))
		b.gesture.phase_turn()
		check(b.gesture.is_processing() and b.gesture.phase_age==0,"phase stamp starts")
		b.gesture._process(.6)
		check(not b.gesture.is_processing(),"phase layer releases after lifetime")
		var serial: int=room.feedback.contact_serial
		var proj := Node2D.new()
		room.add_child(proj); proj.position=p.position
		p.parried.emit(proj)
		check(room.feedback.accents.back().kind=="parry","parry signal")
		for i in 4: p.damaged.emit(1)
		check(room.feedback.accents.size()==2 and room.feedback.accents.back().kind=="wound","bounded wound feedback")
		check(room.feedback.contact_serial==serial,"decorative events never count as hits")
		room.eye.allow_shake=false
		check(room.feedback.quiet(),"accessibility switch sampled")
		room.feedback._process(1.1)
		check(room.feedback.accents.is_empty(),"old marks released")
	game.audio.shutdown(); game.queue_free()
	for i in 10: await process_frame
	print("PASS combat loom: ",n," checks; failures=",bad)
	quit(1 if bad else 0)
