extends RefCounted
## Prefix-addressed: locked leaves never match a shorter fallback.
static var book: Dictionary = {}
static func catalog() -> Dictionary:
	if book.is_empty(): book=JSON.parse_string(FileAccess.get_file_as_string("res://levels/needle_routes.json"))
	return book
static var by_id: Dictionary = {}
static func all() -> Array:
	return catalog().routes
static func find_move(lane: String, word: String, wins: int) -> Dictionary:
	if by_id.is_empty():
		for row in all(): by_id[str(row.lane)+":"+str(row.word)] = row
	var row: Dictionary = by_id.get(lane+":"+word,{})
	if row.is_empty() or tally(wins)<int(row.gate): return {}
	return row
static func tally(mask: int) -> int:
	var n := 0
	for i in 12:
		if mask & (1<<i): n+=1
	return n
static func profile(row: Dictionary) -> Dictionary:
	return catalog().profiles[row.profile]
static func segment(row: Dictionary) -> Dictionary:
	var p := profile(row)
	var dur := float(row.beat)/1000.0
	var depth := str(row.word).length()
	var heavy := str(row.word).ends_with("H")
	var b: Array = p.box
	var strike := (0.34 if heavy else 0.21) + float(row.accent)*0.004
	return {"dur":dur,"hit_on":dur*strike,"hit_off":dur*(strike+(0.34 if heavy else 0.31)),
		"box":Vector4(float(b[0])+depth,float(b[1]),float(b[2]),float(b[3])),
		"dmg":int(p.dmg)+int(depth>=4),"lunge":float(p.lunge)+float(row.accent)*0.38,
		"cancel":0.71 if heavy else 0.62,"hitstop":(0.046 if heavy else 0.022)+float(p.dmg)*0.003,
		"shake":clampf(float(p.dmg)*0.46,0.8,2.9)}