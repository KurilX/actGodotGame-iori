extends Node2D
## Optional traversal machines embedded in actual chambers; alternatives use the side shafts.
## Physics and rendering share the same raised decks. No mechanism consumes a save resource.
const FontKit := preload("res://src/ui/game_font.gd")
var stage
var a: Vector2
var b: Vector2
var mirror: Vector2
var kind: String
var title: String
var cue: String
var decks: Array[AnimatableBody2D] = []
var origins: Array[Vector2] = []
var clock := 0.0
var hold := 0.0
var active := false
var mode := 0
var charge := 0
var last_touch := -1
var events := 0
var blink := 0.0
var tele_lock := false
var tele_landing := Vector2.ZERO
var ice_fall := false
var seen := false
var forward_arch: Array[Vector2] = []
var reverse_arch: Array[Vector2] = []

func configure(s, data: Array) -> void:
	stage = s
	kind = data[0]
	title = data[1]
	cue = data[2]
	var p: Array = s.blueprint.stations
	a = Vector2(p[0][0],p[0][1])
	b = Vector2(p[1][0],p[1][1])
	mirror = Vector2(s.blueprint.mirror[0],s.blueprint.mirror[1])

func _ready() -> void:
	z_index = 4
	if kind in ["bell","vine","fold","loom","ice"]:
		forward_arch=_fit_arch(1)
		reverse_arch=_fit_arch(-1)
	match kind:
		"bell","vine","fold","loom":
			for pos in forward_arch: _deck(pos,48)
			if kind=="fold": _fold(false)
			else: _show_decks(false)
		"lift","tide","clock":
			_deck(a-Vector2(0,3),68)
		"ice":
			for pos in forward_arch: _deck(pos,47)
		_:
			pass

func _deck(at: Vector2, wide: int) -> void:
	var d := AnimatableBody2D.new()
	d.sync_to_physics = true
	d.position = at
	var c := CollisionShape2D.new()
	var rect := RectangleShape2D.new()
	rect.size = Vector2(wide,7)
	c.shape = rect
	c.position.y = 3.5
	c.one_way_collision = true
	d.add_child(c)
	add_child(d)
	decks.append(d)
	origins.append(at)

func _show_decks(on: bool) -> void:
	for d in decks:
		d.collision_layer = 1 if on else 0
		d.visible = on

func _fit_arch(preferred: int) -> Array[Vector2]:
	# Try a long span first, then a short arc or a tight spiral in a narrow shaft.
	# The full actor headroom is tested, not just the deck centre. The mechanism
	# therefore cannot draw its second landing inside the rock of a new room.
	var best: Array[Vector2]=[]
	var score := -1
	for step in [52,40,28,18,9,3]:
		for run in [preferred,-preferred]:
			for rise in [26,22,18]:
				var trial: Array[Vector2]=[]
				var count := 0
				for j in 3:
					var pos:=a+Vector2(run*(step*.57+j*step),-31-j*rise)
					trial.append(pos)
					var space:=Rect2(pos-Vector2(23,40),Vector2(46,44))
					var clear := true
					for s in stage.geometry.solids:
						if space.intersects(Rect2(s[0],s[1],s[2],s[3])):
							clear=false
							break
					if clear: count+=1
				var rank: int=count*1000+(100 if run==preferred else 0)+step
				if rank>score:
					best=trial
					score=rank
				if count==3 and run==preferred: return trial
	# In a narrow offset vertical throat a single uniform arc can straddle a pillar;
	# keep the other two landings and tuck only the obstructed step back into the shaft.
	for i in best.size():
		for tuck in [1.0,.8,.6,.4,.2,0.0,-.2]:
			var placed:=Vector2(lerpf(a.x,best[i].x,tuck),best[i].y)
			var actor:=Rect2(placed-Vector2(13,40),Vector2(26,43))
			var free:=true
			for s in stage.geometry.solids:
				if actor.intersects(Rect2(s[0],s[1],s[2],s[3])): free=false; break
			if free:
				best[i]=placed
				break
	return best

func _fold(rev: bool) -> void:
	var arch:=reverse_arch if rev else forward_arch
	for i in decks.size(): decks[i].position=arch[i]

func _pulse() -> void:
	events += 1
	blink = 0.75
	stage.sound("pickup",-14)

func _physics_process(dt: float) -> void:
	if not is_instance_valid(stage.player) or stage.pending: return
	var p: CharacterBody2D = stage.player
	hold = maxf(0,hold-dt)
	blink = maxf(0,blink-dt)
	var near := -1
	if p.is_on_floor() and p.position.distance_to(a)<27: near = 0
	if kind in ["sand","loom"] and p.is_on_floor() and p.position.distance_to(b)<27: near = 1
	var edge := near>=0 and near!=last_touch
	if not seen and absf(p.position.x-a.x)<135:
		seen = true
		stage.notice(title+"  ·  "+cue,2.7)
	match kind:
		"bell":
			if edge and near==0 and not active:
				active = true
				_show_decks(true)
				_pulse()
		"spore":
			if near==0 and hold<=0:
				p.launch_from_field(535)
				hold = 0.7
				_pulse()
		"lift":
			if p.is_on_floor() and absf(p.position.x-decks[0].position.x)<31 and absf(p.position.y-decks[0].position.y)<3.3 and not active and hold<=0:
				active = true
				hold = 4.6
				_pulse()
			var offset := 0.0
			if active:
				var t := 4.6-hold
				offset = clampf(minf(t,4.6-t)*85,0,126)
				if hold<=0: active = false
			decks[0].position = origins[0]-Vector2(0,offset)
		"ice":
			var stood := false
			for d in decks:
				if p.is_on_floor() and absf(p.position.x-d.position.x)<23 and absf(p.position.y-d.position.y)<5: stood = true
			if not active and stood:
				active = true
				hold = 0.8
				_pulse()
			if active and hold<=0:
				if not ice_fall:
					ice_fall = true
					_show_decks(false)
					hold = 2.1
				else:
					ice_fall = false
					active = false
					_show_decks(true)
		"tide":
			clock += dt
			decks[0].position = origins[0]+Vector2(48*sin(clock*0.82),-53*(1-cos(clock*0.82)))
			if edge: _pulse()
		"sand","mirror":
			if tele_lock and p.position.distance_to(tele_landing)>43: tele_lock = false
			if near>=0 and not tele_lock and hold<=0 and absf(p.velocity.x)<12:
				var dest := b if near==0 else a
				if kind=="mirror" and near==0: dest = mirror
				tele_landing = dest
				p.position = dest-Vector2(0,2)
				p.velocity = Vector2.ZERO
				tele_lock = true
				hold = 1.0
				_pulse()
			elif kind=="mirror" and not tele_lock and hold<=0 and p.is_on_floor() and p.position.distance_to(mirror)<18 and absf(p.velocity.x)<12:
				tele_landing = a
				p.position = a-Vector2(0,2)
				p.velocity = Vector2.ZERO
				tele_lock = true
				hold = 1.0
				_pulse()
		"vine":
			if edge and near==0:
				active = true
				hold = 6.0
				_pulse()
			for i in decks.size():
				var on := active and 6.0-hold>=i*0.23
				decks[i].collision_layer = 1 if on else 0
				decks[i].visible = on
			if hold<=0: active = false
		"wind":
			if absf(p.position.x-a.x)<33 and p.position.y<a.y-2 and p.position.y>a.y-147 and Input.is_action_pressed("jump"):
				p.velocity.y = minf(p.velocity.y,-205)
				if hold<=0:
					hold = 1.0
					_pulse()
		"fold":
			if edge and near==0:
				mode = 1-mode
				_fold(mode==1)
				_pulse()
		"clock":
			if edge and near==0:
				hold = 3.1
				_pulse()
			if hold<=0: clock += dt
			decks[0].position = origins[0]+Vector2(88*sin(clock),-43*(1-cos(clock)))
		"loom":
			if edge and not active:
				charge |= 1<<near
				_pulse()
				if charge==3:
					active = true
					_show_decks(true)
	last_touch = near
	queue_redraw()

func _sigil(pos: Vector2, idx: int) -> void:
	var c: Color = stage.light
	var p := pos-Vector2(0,14)
	draw_line(pos-Vector2(19,0),pos+Vector2(19,0),c,2)
	draw_arc(p,9+blink*4,0,TAU,16,Color(c,.85),1.5)
	match kind:
		"spore","wind","vine":
			draw_polyline(PackedVector2Array([p+Vector2(-5,1),p-Vector2(0,5),p+Vector2(5,1)]),c,2)
			draw_line(p-Vector2(0,5),p+Vector2(0,5),c,1)
		"mirror","fold","loom":
			draw_polyline(PackedVector2Array([p-Vector2(0,6),p+Vector2(5,0),p+Vector2(0,6),p-Vector2(5,0),p-Vector2(0,6)]),c,1.5)
		_:
			draw_arc(p,4,-PI,PI*.62,9,c,2)
			draw_line(p,p+Vector2(3,-5),c)
	if idx==1 and kind=="loom" and charge & 2: draw_circle(p,3,Color.WHITE)

func _draw() -> void:
	if not is_instance_valid(stage): return
	var c: Color = stage.light
	_sigil(a,0)
	if kind=="sand" or kind=="loom": _sigil(b,1)
	if kind=="mirror": _sigil(mirror,1)
	if kind=="wind":
		for j in 6:
			var p := a-Vector2(0,fposmod(stage.time*48+j*24,144))
			draw_arc(p,12,-2.7,-0.44,8,Color(c,.52),1)
	for d in decks:
		if not d.visible: continue
		var sz: Vector2 = d.get_child(0).shape.size
		var rect := Rect2(d.position-Vector2(sz.x/2,0),sz)
		draw_rect(rect,stage.dark)
		draw_rect(rect,Color(c,.78),false,1)
		draw_dashed_line(rect.position+Vector2(2,2),rect.position+Vector2(sz.x-2,2),c,1,3)
		preload("res://src/ui/drop_mark.gd").draw_on(self,Vector2(rect.get_center().x,rect.end.y),c)
	if is_instance_valid(stage.player) and absf(stage.player.position.x-a.x)<125:
		draw_string(FontKit.get_font(),a-Vector2(58,34),title,HORIZONTAL_ALIGNMENT_CENTER,116,10,c)
