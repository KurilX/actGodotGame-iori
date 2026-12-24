extends RefCounted
const Copper := preload("res://src/ui/copper_ui.gd")
const Items := preload("res://src/campaign/relic_book.gd")
const Cast := preload("res://src/campaign/village_cast.gd")
const Pad := preload("res://src/ui/controller_input.gd")
const OPEN_BOX := Rect2(341,81,131,23)
const STALL_X := 245.0
const RESULT := {"equipped":"已嵌入誓环。","removed":"已摘下，仍在行囊中。","full":"四槽已满，先摘下一枚再更换。","missing":"尚未获得。","bought":"道具已收入行囊。","owned":"已经拥有，不会重复扣款。","poor":"铜铢不足，可探索宝箱。","locked":"尚未解锁此货品。","absent":"此村没有此货品。"}

static func wheel_center(touch: bool) -> Vector2:
	return Vector2(119,202) if touch else Vector2(36,228)

static func wheel_hit(touch: bool,at: Vector2) -> bool:
	return wheel_center(touch).distance_to(at)<=30

static func wheel(j: Control,at: Vector2,big: bool) -> void:
	var bag = j.game.relics
	var r := 40.0 if big else 16.0
	var bead := 13.0 if big else 6.0
	j.draw_circle(at,r+bead+3,Copper.VOID)
	j.draw_arc(at,r,0,TAU,32,Copper.EDGE,2)
	j.draw_arc(at,r-bead*.55,0,TAU,32,Copper.GRID,1)
	for index in Items.LIMIT:
		var center := at+Vector2.UP.rotated(index*PI*.5)*r
		var id: String = bag.slots[index] if index<bag.slots.size() else ""
		var tint := Copper.GRID if id=="" else Color(Items.ITEMS[id].ink)
		j.draw_circle(center,bead+1,Copper.EDGE if id!="" else Copper.GRID)
		j.draw_circle(center,bead,Copper.COAL if id=="" else tint.darkened(.64))
		if id!="":
			Copper.label(j,j.font,Items.ITEMS[id].glyph,center.x-bead,center.y+(5 if big else 3),12 if big else 8,tint,2*bead)
		else: j.draw_line(center-Vector2(2,0),center+Vector2(2,0),Copper.DIM,1)
	Copper.label(j,j.font,str(bag.slots.size())+"/4" if big else str(bag.slots.size()),at.x-14,at.y+3,10 if big else 8,Copper.CREAM,28)

static func draw_hud(j: Control) -> void:
	var touch: bool = j.game._touch.is_touch_mode()
	var at := wheel_center(touch)
	wheel(j,at,false)
	Copper.label(j,j.font,"誓环" if touch or Pad.pad else "Q 誓环",at.x-29,at.y+33,8,Copper.GOLD,58)
	var box = j.game.relic_chest
	if not is_instance_valid(box) or box.opened: return
	if box.can_open(j.stage.player):
		Copper.button(j,j.font,OPEN_BOX,"开启针匣"+("  "+Pad.glyph(5) if Pad.pad else "" if touch else "  E"),true)
	elif "compass" in j.game.relics.slots:
		var d: Vector2 = box.position-j.stage.player.position
		var bearing := ("右" if d.x>=0 else "左") if absf(d.x)>absf(d.y) else ("下" if d.y>0 else "上")
		Copper.label(j,j.font,"匣 · %s %d"%[bearing,roundi(d.length())],at.x+26,at.y+4,9,Copper.CREAM)

static func rows(j: Control) -> void:
	var shop: bool = j.page=="relic_shop"
	var book = j.game.relics
	var entries: Array = Items.STORES.get(j.village.area,{}).keys() if shop else Items.ORDER
	for i in entries.size():
		var id: String = entries[i]
		var line: String = Items.ITEMS[id].name
		if shop:
			var status: String = book.offer(j.village.area,id,j.game.wins)
			var short_status: String = {"owned":"已持有","poor":"铜铢不足","locked":"待解锁","available":"可购"}.get(status,"")
			if status=="locked": short_status = "通关第 2 章" if int(Items.STORES[j.village.area][id][1])==3 else "通关第 1 章"
			line += "  %d铢 · %s"%[int(Items.STORES[j.village.area][id][0]),short_status]
		else:
			line += "  "+("已装备" if id in book.slots else "可装备" if id in book.owned else "未获得")
		j._row(Rect2(180,35+24*i,272,21),line,("buy:" if shop else "wear:")+id)
	j._row(Rect2(180,214,272,22),"返回村庄" if shop else "返回游戏","relic_back")

static func draw_sheet(j: Control) -> void:
	var shop: bool = j.page=="relic_shop"
	Copper.plate(j,Rect2(13,9,454,237),Copper.PANEL)
	var seller:Dictionary=Cast.MERCHANTS[j.village.area] if shop else {}
	Copper.label(j,j.font,str(j.village.data.get("name",""))+" · "+str(seller.get("name","")) if shop else "行囊 / 四槽誓环",24,27,13,Copper.GOLD)
	Copper.label(j,j.font,"铜铢 %d"%j.game.relics.wallet,352,26,11,Copper.CREAM,100,true)
	if shop:
		var mood:=1 if j.shop_verdict=="bought" else 2 if j.shop_verdict in ["locked","poor","absent"] else 0
		var portrait:=Cast.portrait(seller.role,mood)
		if portrait:
			Copper.plate(j,Rect2(28,37,124,125),Copper.COAL,Copper.EDGE,4)
			j.draw_texture_rect(portrait,Cast.fit(portrait,Rect2(34,38,112,123)),false)
		Copper.label(j,j.font,seller.trade,22,173,9,Copper.DIM,135)
	else:
		wheel(j,Vector2(91,97),true)
		Copper.label(j,j.font,"同时装备上限 · 4",22,166,10,Copper.DIM,135)
	var desc := "选择右侧条目以查看效果。"
	if not j.keys.is_empty():
		var cmd: String = j.keys[j.cursor][1]
		if ":" in cmd:
			var id := cmd.get_slice(":",1)
			desc = str(Items.ITEMS[id].desc)
	var instructions := "确认以购买 / 返回离开" if shop else "确认以装配 / 摘下"
	Copper.label(j,j.font,instructions,22,181,9,Copper.DIM,135)
	j.draw_multiline_string(j.font,Vector2(23,197),desc,HORIZONTAL_ALIGNMENT_LEFT,148,9,3,Copper.CREAM)
	if j.relic_note!="": j.draw_multiline_string(j.font,Vector2(23,222),j.relic_note,HORIZONTAL_ALIGNMENT_LEFT,148,9,2,Copper.GOLD)
