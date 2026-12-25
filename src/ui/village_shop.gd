extends RefCounted
## Native 480 × 270 merchant panel. Inventory validation and saves stay in RelicBook.
const Items := preload("res://src/campaign/relic_book.gd")
const Cast := preload("res://src/campaign/village_cast.gd")
const FontKit := preload("res://src/ui/game_font.gd")
const FONT_PATH := "res://assets/fonts/fusion_pixel_shop.woff2"
const BUY := Rect2(18,225,103,28)
const ASK := Rect2(125,225,52,28)
const BACK := Rect2(181,225,63,28)
const SPEECH := Rect2(262,179,205,76)
const SKIP := Rect2(422,240,39,12)
const ROW_X := 18
const ROW_Y := 57
const ROW_W := 226
const ROW_STEP := 32
const CREAM := Color("#f4e4c7")
const DIM := Color("#d2bba0")
const GOLD := Color("#e9b67d")
const INTRO := [
	"进来吧，灯还亮着。要找赶路的护符，还是想看看能护身的？",
	"把靴底的泥在门口蹭蹭。柜上的线结还没干，挑好了再伸手。"
]
const PAIRS := [["coil","compass"],["mend","echo"]]
const EXTRA := [
	"走得快，也别漏了岔路。寻匣灯偏过去时，记得停一停。",
	"护住手腕再练空中的针法。要是摔下来，愈线我可不包补。"
]
const LINES := {
	"coil": ["弹簧不是用来硬扛的。它只让你更快准备好下一次冲刺。","扣到袖口上，听见咔哒一声就对了。躲开了就走，别原地等它回簧。"],
	"purse": ["旧箱不算。它认得第一次开盖的响声。","箱盖一抬先别走，穗尖会勾回滚到角落里的铜铢。"],
	"heart": ["有道金缮痕的那面朝外。摘了再戴，裂口可不会自己长好。","瓷片贴着心口。它能替你多撑一下，可不能拿来治伤。"],
	"compass": ["它只认这间屋里的箱子，不会隔墙探路。","到了岔路就看灯芯，偏哪边就往哪边找。别照我，我不是宝箱。","在菌雾里它也认得木头。灯芯偏过去时，小心脚下的湿桥板。"],
	"mend": ["这结只打一次。开过的箱子没有新线可借。","箱盖响一声，线结就替你把伤口收紧一分。"],
	"echo": ["地上的招式不变。它教你在空中接住上一招的尾音。","先跳，再听针尖那第二声。等它响了再出手，别急着落地。"]
}
const DENIED := {
	"owned":"这件已经在你行囊里了，我可不收第二回钱。",
	"poor":"铜铢不够。沿路的匣子里说不定还有，给你先留着。",
	"locked":"那件先替你留着。等你走完该走的路，再来拿也不迟。",
	"absent":"这件不在我今天的货单上。"
}
const STATUS := {"available":"可购买","owned":"已持有","poor":"铜铢不足","locked":"未解锁"}
static var cached_font: Font
static var lantern_glow: GradientTexture2D

static func get_font() -> Font:
	if cached_font == null:
		var f := load(FONT_PATH) as FontFile if ResourceLoader.exists(FONT_PATH) else null
		if f == null and FileAccess.file_exists(FONT_PATH):
			var raw := FontFile.new()
			if raw.load_dynamic_font(FONT_PATH)==OK: f=raw
		if f != null:
			f.antialiasing = TextServer.FONT_ANTIALIASING_NONE
			f.hinting = TextServer.HINTING_NONE
			f.multichannel_signed_distance_field = false
			f.fallbacks = [FontKit.get_font()]
		cached_font = f if f != null else FontKit.get_font()
	return cached_font

static func row_rect(i: int) -> Rect2:
	return Rect2(ROW_X,ROW_Y+ROW_STEP*i,ROW_W,29)

static func choices(j: Control) -> void:
	var entries: Dictionary = Items.STORES.get(j.village.area,{})
	var i := 0
	for id in entries:
		j._row(row_rect(i),str(Items.ITEMS[id].name),"shop_pick:"+id)
		i += 1
	j._row(BUY,"购买","shop_buy")
	j._row(ASK,"询问","shop_ask")
	j._row(BACK,"返回村庄","relic_back")
	j._row(SKIP,"全文","shop_skip")

static func prepare(j: Control) -> void:
	var entries: Dictionary = Items.STORES.get(j.village.area,{})
	j.shop_id = str(entries.keys()[0]) if not entries.is_empty() else ""
	j.shop_verdict = ""
	j.relic_note = ""
	say(j,0,"招呼",INTRO[j.village.area])

static func pair_owned(j: Control) -> bool:
	for id in PAIRS[j.village.area]:
		if id not in j.game.relics.owned: return false
	return true

static func ask(j: Control) -> void:
	if not LINES.has(j.shop_id): return
	var id: String = j.shop_id
	var state: String = j.game.relics.offer(j.village.area,id,j.game.wins)
	say(j,2 if state=="locked" else 0,"询问 · "+Items.ITEMS[id].name,
		DENIED.locked if state=="locked" else LINES[id][0])

static func result(j: Control,id: String,verdict: String,paired_before: bool) -> void:
	if not LINES.has(id): return
	var name: String = Items.ITEMS[id].name
	if verdict!="bought":
		say(j,2 if verdict!="owned" else 0,"未成交 · "+name,DENIED.get(verdict,DENIED.absent))
		return
	var lines: Array = LINES[id]
	var value: String = lines[2] if id=="compass" and j.village.area==1 else lines[1]
	var combo: bool = not paired_before and pair_owned(j)
	# A combined reaction replaces (rather than stacks onto) the base line so it stays readable.
	say(j,1,"搭配 · "+name if combo else "成交 · "+name,EXTRA[j.village.area] if combo else value)

static func say(j: Control,mood: int,kind: String,message: String) -> void:
	j.shop_mood = mood
	j.shop_kind = kind
	j.shop_line = message
	j.shop_chars = 0
	j.shop_tick = 0.0
	j.shop_lines.clear()
	var value := ""
	for index in message.length():
		var glyph := message.substr(index,1)
		if not value.is_empty() and get_font().get_string_size(value+glyph,HORIZONTAL_ALIGNMENT_LEFT,-1,10).x>189:
			var carry := ""
			if value.length()>1 and "，。！？；：、）】”".contains(glyph):
				carry = value.right(1)
				value = value.left(value.length()-1)
			j.shop_lines.append(value)
			value = carry
		value += glyph
	if not value.is_empty(): j.shop_lines.append(value)
	j.queue_redraw()

static func tick(j: Control,delta: float) -> void:
	if j.shop_chars>=j.shop_line.length(): return
	j.shop_tick += delta
	while j.shop_chars<j.shop_line.length():
		var delay := 0.095 if j.shop_chars>0 and j.shop_line.substr(j.shop_chars-1,1) in ["，","。","？","！","；"] else 0.032
		if j.shop_tick<delay: break
		j.shop_tick -= delay
		j.shop_chars += 1

static func label(j: Control,s: String,x: float,y: float,px: int,color := CREAM,width := -1.0) -> void:
	j.draw_string(get_font(),Vector2(x,y),s,HORIZONTAL_ALIGNMENT_LEFT,width,px,color)

static func lantern(j: Control,at: Vector2) -> void:
	if lantern_glow == null:
		var ramp := Gradient.new()
		ramp.colors = PackedColorArray([Color("#fcb77370"),Color("#fcb77300")])
		lantern_glow = GradientTexture2D.new()
		lantern_glow.gradient = ramp
		lantern_glow.width = 96
		lantern_glow.height = 96
		lantern_glow.fill = GradientTexture2D.FILL_RADIAL
		lantern_glow.fill_from = Vector2(.5,.5)
		lantern_glow.fill_to = Vector2(1,.5)
	j.draw_texture_rect(lantern_glow,Rect2(at-Vector2(41,44),Vector2(82,88)),false)
	j.draw_rect(Rect2(at.x-1,35,2,at.y-35),Color("#8a6d52"))
	j.draw_rect(Rect2(at-Vector2(6,4),Vector2(12,14)),Color("#a17a4d"))
	j.draw_rect(Rect2(at-Vector2(4,6),Vector2(8,18)),Color("#d5a56a"))
	for x in [-2,2]:
		j.draw_rect(Rect2(at.x+x,at.y-4,1,13),Color("#ffe1a1"))

static func focused(j: Control,id: String) -> bool:
	return not j.keys.is_empty() and j.keys[clampi(j.cursor,0,j.keys.size()-1)][1]==id

static func button(j: Control,rect: Rect2,s: String,action: String,color: Color,enabled := true) -> void:
	var is_focus := focused(j,action) or rect.has_point(j.get_local_mouse_position())
	j.draw_rect(rect,color)
	j.draw_rect(rect,GOLD if is_focus else Color("#81604b"),false,1)
	var px := 9 if rect.size.y>12 else 8
	var tw := get_font().get_string_size(s,HORIZONTAL_ALIGNMENT_LEFT,-1,px).x
	label(j,s,rect.get_center().x-tw*.5,rect.get_center().y+3,px,CREAM if enabled else DIM)

static func draw(j: Control) -> void:
	var area: int = j.village.area
	var green := area==1
	var seller: Dictionary = Cast.MERCHANTS[area]
	var book = j.game.relics
	var stock: Dictionary = Items.STORES[area]
	j.draw_rect(Rect2(0,0,480,270),Color("#211918"))
	j.draw_rect(Rect2(9,8,244,254),Color("#302b22") if green else Color("#352824"))
	j.draw_rect(Rect2(253,8,218,254),Color("#383626") if green else Color("#423029"))
	j.draw_rect(Rect2(9,8,462,254),Color("#86674f"),false,1)
	j.draw_line(Vector2(253,8),Vector2(253,262),Color("#1e1816"),2)
	# Shelf silhouettes, divided noren, and restrained paper-lamp glows.
	for x in [269,421]:
		for y in [88,111,132]:
			j.draw_rect(Rect2(x,y,32,2),Color("#77634a"))
			j.draw_rect(Rect2(x+5,y-7,7,6),Color("#916f58"))
			j.draw_rect(Rect2(x+17,y-10,9,9),Color("#6e644d"))
	for i in 3:
		j.draw_rect(Rect2(271+i*60,15,58,20),Color("#505945") if green else Color("#763e2f"))
		j.draw_rect(Rect2(271+i*60,33,58,2),Color("#777a53") if green else Color("#a95840"))
	label(j,"织物铺",346,30,10,GOLD)
	lantern(j,Vector2(293,66))
	lantern(j,Vector2(433,66))
	var portrait := Cast.portrait(seller.role,j.shop_mood)
	if portrait:
		j.draw_texture_rect(portrait,Rect2(306,33,112,204),false)
	# Opaque counter sits over the full source sprite. No legs remain visible.
	j.draw_rect(Rect2(254,143,216,118),Color("#524631") if green else Color("#56372a"))
	for x in range(266,470,38):
		j.draw_rect(Rect2(x,155,1,105),Color("#33271e"))
		j.draw_rect(Rect2(x+9,163,3,2),Color("#8c6848"))
	j.draw_rect(Rect2(254,143,216,8),Color("#ad7650"))
	j.draw_rect(Rect2(254,143,216,2),Color("#ca9660"))
	j.draw_rect(Rect2(254,150,216,2),Color("#37251c"))
	j.draw_rect(SPEECH,Color("#271e21"))
	j.draw_rect(SPEECH,Color("#b58b65"),false,1)
	label(j,str(seller.name),270,193,12,GOLD)
	label(j,str(j.shop_kind),301,193,8,DIM,159)
	var remaining: int = j.shop_chars
	var y := 208
	for line: String in j.shop_lines:
		if remaining<=0: break
		label(j,line.substr(0,remaining),270,y,10,CREAM,189)
		remaining -= line.length()
		y += 11
	if j.shop_chars<j.shop_line.length() or focused(j,"shop_skip"):
		button(j,SKIP,"全文","shop_skip",Color("#4e352b"))
	label(j,str(seller.name)+("的苔线铺" if green else "的织物铺"),18,31,17)
	label(j,str(j.village.data.get("name",""))+" · 织物商店",19,46,9,DIM)
	label(j,"铜铢 "+str(book.wallet),176,31,10,GOLD,68)
	var i := 0
	for id in stock:
		var rect := row_rect(i)
		var active: bool = id==j.shop_id
		j.draw_rect(rect,(Color("#55533d") if green else Color("#633c31")) if active else Color("#3b342a") if green else Color("#42322b"))
		if active or focused(j,"shop_pick:"+id):
			j.draw_rect(rect,Color("#b58b65"),false,1)
		var tint := Color(Items.ITEMS[id].ink)
		j.draw_rect(Rect2(rect.position+Vector2(7,6),Vector2(16,16)),Color("#211919"))
		label(j,Items.ITEMS[id].glyph,rect.position.x+9,rect.position.y+18,10,tint)
		label(j,Items.ITEMS[id].name,rect.position.x+29,rect.position.y+13,12)
		label(j,STATUS.get(book.offer(area,id,j.game.wins),""),rect.position.x+30,rect.position.y+24,8,DIM)
		label(j,str(stock[id][0]),rect.end.x-24,rect.position.y+18,11,GOLD)
		i += 1
	if stock.has(j.shop_id):
		var offer: String = book.offer(area,j.shop_id,j.game.wins)
		var detail: String = Items.ITEMS[j.shop_id].desc
		if offer=="locked":
			detail += " 通关前两章。" if stock[j.shop_id][1]==3 else " 通关第一章。"
		j.draw_rect(Rect2(18,190,226,27),Color("#261d1e"))
		label(j,detail,24,207,9,DIM,216)
		var action := "购买 · "+str(stock[j.shop_id][0])
		if offer!="available": action = STATUS.get(offer,"不可购买")
		button(j,BUY,action,"shop_buy",Color("#81482f") if offer=="available" else Color("#45342e"),offer=="available")
	button(j,ASK,"询问","shop_ask",Color("#432e26"))
	button(j,BACK,"返回村庄","relic_back",Color("#432e26"))
