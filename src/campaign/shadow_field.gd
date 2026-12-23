extends RefCounted
## Spatial index of emitters that actually cast onto the play plane. Positions,
## radius and drive are world pixels / linear power, not camera-space decoration.
const CELL:=128.
const MAX_RADIUS:=270.
const MAX_PER_CELL:=12
const MAX_MOVING:=4
const EMPTY: Array=[]
class Lamp:
	var at:Vector2
	var radius:float
	var power:float
	var active:=true
	var moving:=false
	func _init(p:Vector2,r:float,w:float)->void:
		at=p;radius=r;power=w

var emitters:Array[Lamp]=[]
var cells:Dictionary={}
var mobile:Array[Lamp]=[]
var revision:=0
var dirty:=true
var peak_bucket:=0

func add(at:Vector2,radius:float,power:float,moving:=false)->int:
	if not at.is_finite() or not is_finite(radius) or not is_finite(power):return -1
	if moving and mobile.size()>=MAX_MOVING:return -1
	var lamp:=Lamp.new(at,clampf(radius,8.,MAX_RADIUS),clampf(power,0.,2.))
	lamp.moving=moving
	emitters.append(lamp)
	if moving:mobile.append(lamp)
	else:dirty=true
	revision+=1
	return emitters.size()-1

func change(id:int,at:Vector2,radius:float,power:float,active:=true)->void:
	if id<0 or id>=emitters.size() or not at.is_finite() or not is_finite(radius) or not is_finite(power):return
	var lamp:=emitters[id]
	radius=clampf(radius,8.,MAX_RADIUS);power=clampf(power,0.,2.)
	if at==lamp.at and radius==lamp.radius and power==lamp.power and active==lamp.active:return
	# Energy and on/off are live without re-indexing spatial membership.
	dirty=dirty or (not lamp.moving and (at!=lamp.at or radius!=lamp.radius))
	lamp.at=at;lamp.radius=radius;lamp.power=power;lamp.active=active
	revision+=1

func clear()->void:
	cells.clear();emitters.clear();mobile.clear();dirty=false;revision+=1

func _bin(p:Vector2)->Vector2i:
	return Vector2i(floori(p.x/CELL),floori(p.y/CELL))

func _index()->void:
	cells.clear()
	peak_bucket=0
	for lamp in emitters:
		if lamp.moving:continue
		var a:=_bin(lamp.at-Vector2.ONE*lamp.radius)
		var b:=_bin(lamp.at+Vector2.ONE*lamp.radius)
		for y in range(a.y,b.y+1):
			for x in range(a.x,b.x+1):
				var key:=Vector2i(x,y)
				var cell_min:=Vector2(key)*CELL
				var on_cell:=lamp.at.clamp(cell_min,cell_min+Vector2.ONE*CELL)
				if on_cell.distance_squared_to(lamp.at)>lamp.radius*lamp.radius:continue
				if not cells.has(key):cells[key]=[]
				var bucket:Array=cells[key]
				bucket.append(lamp)
	for key:Vector2i in cells:
		var bucket:Array=cells[key]
		peak_bucket=maxi(peak_bucket,bucket.size())
		if bucket.size()<=MAX_PER_CELL:continue
		# No shipped room is this dense. Budget excessive authored/modded sets by
		# geometric reach, never toggling winners based on a moving actor/power.
		var center:=(Vector2(key)+Vector2(.5,.5))*CELL
		bucket.sort_custom(func(a:Lamp,b:Lamp)->bool:
			return center.distance_squared_to(a.at)/(a.radius*a.radius)<center.distance_squared_to(b.at)/(b.radius*b.radius))
		bucket.resize(MAX_PER_CELL)
	dirty=false

func sample(feet:Vector2,receiver_y:float,body_mid:=22.)->Vector3:
	if dirty:_index()
	var key:=_bin(feet-Vector2(0,body_mid))
	if not cells.has(key) and mobile.is_empty():return Vector3.ZERO
	var signed_sum:=0.
	var side_sum:=0.
	var total:=0.
	var peak:=0.
	var test:=feet-Vector2(0,body_mid)
	var local:Array=cells.get(key,EMPTY)
	for type in (1 if mobile.is_empty() else 2):
		var group:Array=local if type==0 else mobile
		for lamp:Lamp in group:
			if not lamp.active or lamp.power<=.0:continue
			var gap:=feet.y-lamp.at.y
			if gap<=5.:continue
			var ray:=test-lamp.at
			var range_sq:=ray.length_squared()/(lamp.radius*lamp.radius)
			if range_sq>=1.:continue
			var spill:=(1.-range_sq)*(1.-range_sq)
			var w:=spill*lamp.power*smoothstep(5.,22.,gap)
			var dir:=clampf(ray.x/maxf(28.,receiver_y-lamp.at.y),-1.01,1.01)
			signed_sum+=w*dir;side_sum+=w*absf(dir);total+=w;peak=maxf(peak,w)
	if total<.008:return Vector3.ZERO
	# Continuous weighted bearing, no nearest-light snap. Opposing lights fill
	# each other's shadow; same-side lights reinforce instead of darkening twice.
	var bearing:=signed_sum/total
	var fill:=lerpf(1.,.58+.42*clampf(absf(signed_sum)/maxf(.001,side_sum),0.,1.),smoothstep(.0,.16,side_sum))
	var power:=clampf((peak*.77+total*.23)*fill,0.,1.)
	return Vector3(bearing*.51,-.155-.054*absf(bearing),power)
