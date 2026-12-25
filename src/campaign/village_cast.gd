extends RefCounted
## One lazily-loaded atlas per resident. The street and dialogue UI share it.
const SURVEYOR := "bridge_surveyor"
const KEYS := ["potter","ferryman","child","grower","weaver","listener","bronze","spore",SURVEYOR]
const SURVEY_ATLAS := "res://art/villages/bridge_surveyor_dialogue.png"
# Use the approved surveyor portrait sheet verbatim.
const SURVEY_REGIONS := [Rect2(86,108,374,842),Rect2(573,108,374,842),Rect2(1081,108,374,842)]
const MERCHANTS := [{"role":"bronze","name":"铜枝","trade":"瓷灯村织物流商"},{"role":"spore","name":"苔织","trade":"菌桥村织物流商"}]
const NATIVE := 100
const PORTRAIT := Vector2(240,430)
const PORTRAIT_ROW := 104
const WORLD_SIZE := 80.0
const MOOD := {
	"potter":[[0,2],1],"ferryman":[[0,2],1],"child":[[2,1],0],
	"grower":[[0,1],2],"weaver":[[0,2],1],"listener":[[2,1],0]
}
static var sheets: Dictionary = {}
static var crops: Dictionary = {}
static var missing: Dictionary = {}

static func _crop(path:String,area:Rect2,key:String)->Texture2D:
	if crops.has(key):return crops[key]
	if missing.has(path):return null
	if not sheets.has(path):
		var sheet:=load(path) as Texture2D if ResourceLoader.exists(path) else null
		if not sheet:
			missing[path]=true
			return null
		sheets[path]=sheet
	var atlas:=sheets[path] as Texture2D
	if not Rect2(Vector2.ZERO,atlas.get_size()).encloses(area):return null
	var view:=AtlasTexture.new()
	view.atlas=atlas
	view.region=area
	view.filter_clip=true
	crops[key]=view
	return view

static func _sheet(role:String)->String:
	return "res://art/villages/cast_v2/"+role+".png"

static func texture(role:String,tag:String)->Texture2D:
	if role not in KEYS:return null
	if tag.length()!=2 or tag[0]!="s" or not tag[1].is_valid_int():return null
	var index:=tag[1].to_int()
	if index<0 or index>3:return null
	return _crop(_sheet(role),Rect2(index*NATIVE,0,NATIVE,NATIVE),role+"_"+tag)

static func frame_index(role:String,clock:float,perform:bool)->int:
	# 0/1 breathe. Briefly use the third pose, then settle back in the fourth.
	var phase:=fposmod(clock+float(maxi(KEYS.find(role),0))*.47,3.72)
	if phase>=3.48:return 3
	if phase>=3.34:return 2
	return int(phase*(3.4 if perform else 2.45))%2

static func frame(role:String,clock:float,perform:bool)->Texture2D:
	return texture(role,"s%d"%frame_index(role,clock,perform))

static func portrait(role:String,mood:int)->Texture2D:
	if role not in KEYS:return null
	var index:=clampi(mood,0,2)
	if role==SURVEYOR:
		return _crop(SURVEY_ATLAS,SURVEY_REGIONS[index],role+"_p"+str(index))
	return _crop(_sheet(role),Rect2(index*PORTRAIT.x,PORTRAIT_ROW,PORTRAIT.x,PORTRAIT.y),role+"_p"+str(index))

static func fit(tex:Texture2D,area:Rect2)->Rect2:
	var full:=tex.get_size()
	var dimensions:=full*minf(area.size.x/full.x,area.size.y/full.y)
	return Rect2(area.get_center()-dimensions*.5,dimensions)

static func mood(role:String,line:int,count:int,returning:bool)->int:
	var route:Array=MOOD.get(role,[[0,1],0])
	if returning:return int(route[1])
	if count>1:return int(route[0][mini(line,1)])
	return 0

static func height(_role:String)->float:
	return 51.2

static func sprite(c:Control,role:String,feet:Vector2,clock:float,facing:int,perform:bool,tone:Color=Color.WHITE)->bool:
	var tex:=frame(role,clock,perform)
	if not tex:return false
	c.draw_set_transform(feet.round(),0.,Vector2(signi(facing) if facing!=0 else 1,1))
	c.draw_texture_rect(tex,Rect2(-WORLD_SIZE*.5,-WORLD_SIZE,WORLD_SIZE,WORLD_SIZE),false,tone)
	c.draw_set_transform(Vector2.ZERO)
	return true
