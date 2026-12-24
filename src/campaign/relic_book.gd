extends RefCounted
## Versioned inventory independent of any individual scene or helper UI.
const LIMIT := 4
const CURRENCY_MAX := 9999
const ORDER := ["wind","coil","purse","heart","compass","echo","mend"]
const ITEMS := {
	"wind":{"name":"风行结","glyph":"风","ink":"a5e3d0","desc":"步行与奔跑速度提高 18%。"},
	"coil":{"name":"回簧扣","glyph":"簧","ink":"f7b478","desc":"冲刺冷却缩短 25%；无敌时间不变。"},
	"purse":{"name":"拾金穗","glyph":"穗","ink":"edce79","desc":"每次首次开启宝箱，多得 2 枚铜铢。"},
	"heart":{"name":"护心瓷","glyph":"瓷","ink":"eda8b7","desc":"最大生命 +1；摘装不会免费回复。"},
	"compass":{"name":"寻匣灯","glyph":"灯","ink":"9cd1f0","desc":"提示本室未开宝箱的方向与距离。"},
	"echo":{"name":"鸣空针","glyph":"鸣","ink":"c0acf0","desc":"开启空中回响的专属连段分支。"},
	"mend":{"name":"愈线绣","glyph":"绣","ink":"a6d88e","desc":"首次开启宝箱时回复 1 点生命。"}
}
# [price, cleared chapter mask]; locations have distinct stock and progression.
const STORES := {
	0:{"coil":[6,0],"purse":[8,0],"heart":[12,1],"compass":[7,0]},
	1:{"compass":[7,0],"mend":[10,0],"echo":[16,3],"heart":[12,1]}
}
const SPECIAL := {"0.0":"wind","1.1":"purse","3.1":"echo","5.0":"heart","7.1":"mend","9.0":"coil","10.1":"compass"}
var wallet := 0
var owned: Array[String] = []
var slots: Array[String] = []
var opened: Array[String] = []

static func chest_key(zone: int, room: int) -> String:
	return "%d.%d" % [zone,room] if zone>=0 and zone<12 and room in [0,1] else ""

static func has_chest(key: String) -> bool:
	var parts := key.split(".")
	return parts.size()==2 and parts[0].is_valid_int() and parts[1].is_valid_int() and key==chest_key(int(parts[0]),int(parts[1])) and not key.is_empty()

func load_state(value: Variant) -> void:
	wallet = 0
	owned.clear()
	slots.clear()
	opened.clear()
	if not value is Dictionary: return
	var raw: Variant = value.get("wallet",0)
	if typeof(raw) in [TYPE_INT,TYPE_FLOAT] and is_finite(float(raw)):
		wallet = clampi(int(raw),0,CURRENCY_MAX)
	for field in ["owned","slots","opened"]:
		var ids: Variant = value.get(field,[])
		if not ids is Array: continue
		for id in ids:
			if not id is String: continue
			if field=="owned" and ITEMS.has(id) and id not in owned: owned.append(id)
			elif field=="slots" and id in owned and id not in slots and slots.size()<LIMIT: slots.append(id)
			elif field=="opened" and has_chest(id) and id not in opened: opened.append(id)

func export_state() -> Dictionary:
	return {"v":1,"wallet":wallet,"owned":owned.duplicate(),"slots":slots.duplicate(),"opened":opened.duplicate()}

func toggle(id: String) -> String:
	if id not in owned or not ITEMS.has(id): return "missing"
	if id in slots:
		slots.erase(id)
		return "removed"
	if slots.size()>=LIMIT: return "full"
	slots.append(id)
	return "equipped"

func effects() -> Dictionary:
	return {"move_scale":1.18 if "wind" in slots else 1.0,
		"dash_cooldown_scale":0.75 if "coil" in slots else 1.0,"air_echo":"echo" in slots,
		"extra_heart":int("heart" in slots),"chest_bonus":2 if "purse" in slots else 0,
		"compass":"compass" in slots,"chest_heal":int("mend" in slots)}

func open_chest(zone: int, room: int) -> Dictionary:
	var key := chest_key(zone,room)
	if key.is_empty() or key in opened: return {}
	var traits := effects()
	var amount := mini(6 + room*2 + int(traits.chest_bonus),CURRENCY_MAX-wallet)
	var item := str(SPECIAL.get(key,""))
	opened.append(key)
	wallet += amount
	if item!="" and item not in owned: owned.append(item)
	else: item = ""
	return {"item":item,"coins":amount,"heal":traits.chest_heal}

func offer(zone: int,id: String,wins: int) -> String:
	if not STORES.has(zone) or not STORES[zone].has(id): return "absent"
	if zone!=0 and not bool(wins & (1<<(zone-1))): return "locked"
	if id in owned: return "owned"
	var line: Array = STORES[zone][id]
	if (wins & int(line[1])) != int(line[1]): return "locked"
	if wallet<int(line[0]): return "poor"
	return "available"

func buy(zone: int,id: String,wins: int) -> String:
	var verdict := offer(zone,id,wins)
	if verdict!="available": return verdict
	wallet -= int(STORES[zone][id][0])
	owned.append(id)
	return "bought"
