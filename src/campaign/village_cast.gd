extends RefCounted
const KEYS:=["potter","ferryman","child","grower","weaver","listener","bronze","spore"]
const MERCHANTS:=[{"role":"bronze","name":"铜枝","trade":"瓷灯村织物流商"},{"role":"spore","name":"苔织","trade":"菌桥村织物流商"}]
const HEIGHTS:=[42.,45.,36.,44.,44.,43.,43.,43.]
const MOOD:={
	"potter":[[0,2],1],"ferryman":[[0,2],1],"child":[[2,1],0],
	"grower":[[0,1],2],"weaver":[[0,2],1],"listener":[[2,1],0]
}
static var textures:Dictionary={}
static var unavailable:Dictionary={}

static func texture(role:String,tag:String)->Texture2D:
	var key:=role+"_"+tag
	if textures.has(key):return textures[key]
	if unavailable.has(key) or role not in KEYS:return null
	var path:="res://art/villages/"+key+".png"
	var result:=load(path) as Texture2D if ResourceLoader.exists(path) else null
	if result:textures[key]=result
	else:unavailable[key]=true
	return result

static func frame(role:String,clock:float,perform:bool)->Texture2D:
	# Natural blink is four frames on a stable base; not a looping vertical hop.
	var i:=KEYS.find(role)
	var phase:=fposmod(clock+float(i)*.37,4.63)
	var n:int=3 if phase>4.49 else (1 if perform else [0,1,2,0][int(phase*2.65)%4])
	return texture(role,"s%d"%n)

static func portrait(role:String,mood:int)->Texture2D:
	var img:=texture(role,"p%d"%clampi(mood,0,2))
	return img if img else texture(role,"p0")

static func mood(role:String,line:int,count:int,returning:bool)->int:
	var route:Array=MOOD.get(role,[[0,1],0])
	if returning:return int(route[1])
	if count>1:return int(route[0][mini(line,1)])
	return 0

static func height(role:String)->float:
	var n:=KEYS.find(role)
	return HEIGHTS[n] if n>=0 else 40.

static func sprite(c:Control,role:String,feet:Vector2,clock:float,facing:int,perform:bool,tone:Color=Color.WHITE)->bool:
	var tex:=frame(role,clock,perform)
	if not tex:return false
	var tall:=80.
	# Art is on the same 80-world-pixel canvas and grounded origin as Ori.
	var foot_y:=93. if role=="child" else 96.
	c.draw_set_transform(feet.round(),0.,Vector2(signi(facing) if facing!=0 else 1,1))
	c.draw_texture_rect(tex,Rect2(-tall*.5,-tall*foot_y*.01,tall,tall),false,tone)
	c.draw_set_transform(Vector2.ZERO)
	return true
