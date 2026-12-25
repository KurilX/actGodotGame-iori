extends RefCounted
## Explicit graph, never +/- room arithmetic. Doors share a two-ended authored
## route; the spawn lies just inside the destination jamb, not at a world origin.
const NAMES := ["月蚀门廊","裂窗中殿","倒钟楼","红汐蓄水池","守夜祭衣间","档案长廊","风铎桥","彩窗工坊","沉棺渡口","镜祷回廊","星盘穹台","赎火铸坊","灰纱圣坛","月轮升井","圣器前庭","血月礼拜堂"]
const SHORT := ["门廊","中殿","倒钟楼","蓄水池","祭衣间","档案廊","风铎桥","彩窗坊","沉棺渡","镜祷廊","星穹台","铸坊","灰纱坛","月轮井","前庭","礼拜堂"]
const WIDTH := [760,920,680,850,680,830,840,790,880,815,810,850,775,710,760,480]
const MAP := [Vector2(34,128),Vector2(94,128),Vector2(207,64),Vector2(206,208),Vector2(300,158),Vector2(145,172),Vector2(145,85),Vector2(205,121),Vector2(147,212),Vector2(213,163),Vector2(276,68),Vector2(272,207),Vector2(271,117),Vector2(340,84),Vector2(390,119),Vector2(444,119)]
const BOSS_SCRIPT := "res://src/crimson_chapel/mothkeeper.gd"
# [target, x, supporting platform top, optional lock]. Each lock belongs to a
# link, not an individual direction. Additional kill/warp flags are unnecessary.
const PORTS := [
	[[-1,42,228],[1,711,228],[4,536,144,"shortcut"]],
	[[0,40,228],[6,411,126],[5,866,228],[8,705,156]],
	[[6,40,228],[10,626,86]],
	[[8,42,228],[11,802,228]],
	[[11,53,228],[12,409,228],[0,271,159,"shortcut"],[13,626,228]],
	[[1,45,228],[7,408,157],[9,780,228]],
	[[1,45,228],[2,784,228],[7,444,123]],
	[[5,42,228],[6,180,159],[11,742,228],[9,500,124]],
	[[1,45,228],[3,835,228],[11,577,158]],
	[[5,38,228],[7,453,127],[12,761,228]],
	[[2,45,228],[12,352,153],[13,760,228]],
	[[3,45,228],[7,222,155],[8,566,158],[4,804,228]],
	[[9,38,228],[10,429,151],[4,719,228]],
	[[4,41,228],[10,153,180],[14,654,92]],
	[[13,47,228],[15,710,228,"seals"]],
	[[14,32,218,"victory"],[14,452,218,"victory"]]
]
const ALTARS:={2:Vector2(540,86),3:Vector2(620,139),4:Vector2(310,228),14:Vector2(518,228)}
const BOUNDS_HEIGHT:=290
static func initial(raw:Variant={}) -> Dictionary:
	var d:Dictionary=raw if raw is Dictionary else {}
	var cp:int=clampi(int(d.get("checkpoint",0)),0,14) if d.get("checkpoint",0) is int or d.get("checkpoint",0) is float else 0
	return {"active":d.get("active",false)==true,"checkpoint":cp if cp in [0,4,14] else 0,
		"bell":d.get("bell",false)==true,"sluice":d.get("sluice",false)==true,
		"shortcut":d.get("shortcut",false)==true,"won":d.get("won",false)==true,
		"seen":clampi(int(d.get("seen",0)) if d.get("seen",0) is int or d.get("seen",0) is float else 0,0,65535)}
static func edges()->Array:
	var e:Array=[]
	for i in PORTS.size():
		for pt in PORTS[i]:
			if pt[0]>i and not e.has([i,pt[0]]):e.append([i,pt[0]])
	return e

# [left, top, width]; heights are tuned for Iori's unupgraded 58 px jump.
const LEDGES := [
	[[285,193,83],[365,158,79],[440,144,144]],
	[[191,194,85],[279,158,75],[355,126,150],[600,193,68],[665,156,96]],
	[[85,193,71],[167,156,82],[246,125,80],[408,115,80],[483,86,152]],
	[[146,198,80],[260,175,78],[377,155,76],[492,177,77],[585,139,97],[704,178,64]],
	[[109,194,80],[188,159,165],[374,192,77]],
	[[129,195,92],[237,163,84],[348,157,110],[474,134,128],[634,174,76]],
	[[128,194,72],[211,160,92],[337,145,61],[414,123,110],[560,150,79],[651,181,97]],
	[[77,193,79],[154,159,85],[262,174,96],[385,148,78],[472,124,128],[618,168,84]],
	[[129,198,81],[222,179,96],[351,185,70],[475,191,79],[554,158,89],[689,182,94]],
	[[126,188,83],[229,153,78],[335,140,91],[430,127,92],[567,156,82],[647,190,65]],
	[[113,196,96],[229,161,79],[318,153,90],[447,133,89],[558,111,84],[667,151,86]],
	[[89,195,78],[174,155,104],[333,184,84],[447,194,69],[532,158,98],[651,176,96]],
	[[119,191,83],[225,152,78],[324,136,73],[405,151,102],[536,127,86],[636,166,81]],
	[[130,180,85],[91,207,67],[219,145,74],[472,121,87],[556,92,120]],
	[[159,199,76],[246,166,83],[347,141,104],[486,162,78],[579,194,94]],[]]
# Broad lower paths in the paired corridors contrast with narrow bridges,
# suspended reading galleries, vertical climbs and recoverable sunken sections.
const DIPS:={5:[465,569],6:[535,667],7:[275,360],8:[294,430],9:[547,662],10:[420,527],11:[303,394],12:[515,600],13:[303,448]}
static func platforms(i:int)->Array:
	var p:Array=[]
	var ground:=218 if i==15 else 228
	if DIPS.has(i):
		var pit:Array=DIPS[i];p=[Rect2(0,ground,pit[0],64),Rect2(pit[1],ground,WIDTH[i]-pit[1],64),Rect2(pit[0],ground+33,pit[1]-pit[0],48)]
	else:p=[Rect2(0,ground,WIDTH[i],64)]
	for piece in LEDGES[i]:p.append(Rect2(piece[0],piece[1],piece[2],10))
	return p
static func doors(i:int)->Array:
	var result:Array=[]
	for point in PORTS[i]:
		var dest:int=point[0];var arrival:=Vector2.ZERO
		if dest>=0:
			for other in PORTS[dest]:
				if other[0]==i:
					arrival=Vector2(other[1]+(12 if int(other[1])<WIDTH[dest]/2 else -12),other[2]-2)
					break
		result.append({"to":dest,"p":Vector2(point[1],point[2]),"arrival":arrival,"gate":point[3] if point.size()>3 else ""})
	return result
const CREATURES := [
	[["sexton",460,228]], [["moth",346,126],["sexton",741,228]], [["moth",285,125],["gargoyle",444,228]],
	[["censer",377,228],["moth",674,139]], [], [["scribe",389,157],["hound",642,228]],
	[["chorister",435,123],["hound",703,228]], [["moth",505,124],["lodestar",369,228]],
	[["reliquary",708,228],["censer",202,228]], [["scribe",462,127],["lamplighter",647,190]],
	[["lodestar",553,228],["gargoyle",309,228]], [["censer",237,228],["lamplighter",574,158]],
	[["chorister",339,228],["reliquary",651,228]], [["gargoyle",463,228],["moth",549,121]],
	[["hound",270,228],["sexton",579,228]], []]
static func spawns(i:int)->Array:return CREATURES[i]
static func gate_open(gate:String,state:Dictionary)->bool:
	match gate:
		"seals":return state.bell and state.sluice
		"shortcut":return state.shortcut
		"victory":return state.won
	return true