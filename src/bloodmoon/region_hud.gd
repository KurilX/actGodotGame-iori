extends Control
const Copper:=preload("res://src/ui/copper_ui.gd")
const Routes:=preload("res://src/bloodmoon/region_book.gd")
const Pad:=preload("res://src/ui/controller_input.gd")
const MAP:=Rect2(390,6,82,22)
const TOUCH_ACT:=Rect2(333,36,139,22)
const BACK:=Rect2(33,219,120,25)
const MENU:=Rect2(325,219,122,25)
var stage:Node
var font:Font
var opened:=false
func _ready()->void:
	mouse_filter=Control.MOUSE_FILTER_IGNORE;process_mode=Node.PROCESS_MODE_ALWAYS
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	font=preload("res://src/ui/village_shop.gd").get_font()
func label(p:Vector2,s:String,n:int,c:Color,w:float=-1.)->void:
	draw_string(font,p,s,HORIZONTAL_ALIGNMENT_LEFT,w,n,c)
func toggle()->void:
	opened=not opened
	stage.player.suppress_modal_inputs()
	get_tree().paused=opened
	var game:=stage.get_parent()
	if game and game.get("_touch")!=null:game._touch.set_modal_active(opened)
	queue_redraw()
func _input(e:InputEvent)->void:
	if not is_instance_valid(stage) or not is_visible_in_tree():return
	var k:=KEY_NONE;var inter:=false;var map:=false;var click:=false;var pos:=Vector2.ZERO
	if e is InputEventKey and e.pressed and not e.echo:
		k=e.keycode;inter=k in [KEY_E,KEY_UP];map=k in [KEY_M,KEY_ESCAPE]
	elif e is InputEventJoypadButton and e.pressed:
		inter=e.button_index==JOY_BUTTON_RIGHT_SHOULDER
		map=e.button_index in [JOY_BUTTON_BACK,JOY_BUTTON_START]
	elif (e is InputEventScreenTouch and e.pressed) or (e is InputEventMouseButton and e.pressed and e.button_index==MOUSE_BUTTON_LEFT and e.device!=InputEvent.DEVICE_ID_EMULATION):
		click=true;pos=make_input_local(e).position
		inter=TOUCH_ACT.has_point(pos);map=MAP.has_point(pos)
	if opened:
		if map or (click and BACK.has_point(pos)) or k==KEY_ENTER or (e is InputEventJoypadButton and e.pressed and e.button_index==JOY_BUTTON_B):toggle()
		elif (click and MENU.has_point(pos)) or k==KEY_Q or (e is InputEventJoypadButton and e.pressed and e.button_index==JOY_BUTTON_Y):
			toggle();stage.save_quit.emit()
		get_viewport().set_input_as_handled()
	elif map:
		toggle();get_viewport().set_input_as_handled()
	elif inter and stage.interact():get_viewport().set_input_as_handled()

func _draw()->void:
	if not stage or not is_instance_valid(stage.player):return
	var c:=Color("dec5aa");var amber:=Color("f4ce88");var red:=Color("e27887");var dim:=Color("998d9e")
	if opened:
		draw_rect(Rect2(0,0,480,270),Color("110f1bef"));Copper.plate(self,Rect2(12,11,456,247),Color("241d2b"))
		label(Vector2(30,35),"血月回廊　/　巡礼图",16,amber)
		label(Vector2(30,49),"亮线：已踏访　 虚线：回程捷径　 ◇：双印门",10,c)
		for pair in Routes.edges():
			var a:Vector2=Routes.MAP[pair[0]];var b:Vector2=Routes.MAP[pair[1]]
			if pair==[0,4]:
				for end in [a,b]:draw_dashed_line(end,Vector2(end.x,222),dim,1,4)
				draw_dashed_line(Vector2(a.x,222),Vector2(b.x,222),amber if stage.state.shortcut else dim,1,4)
			elif pair==[14,15]:
				var seal_col:=amber if Routes.gate_open("seals",stage.state) else red
				draw_line(a,b,seal_col,2)
				var m:=a.lerp(b,0.5)
				draw_colored_polygon(PackedVector2Array([m+Vector2(0,-5),m+Vector2(5,0),m+Vector2(0,5),m+Vector2(-5,0)]),seal_col)
			else:draw_line(a,b,c if (stage.state.seen&(1<<pair[0])) and (stage.state.seen&(1<<pair[1])) else Color("5b5064"),2)
		for i in Routes.NAMES.size():
			var p:Vector2=Routes.MAP[i];var col:=amber if i==stage.area else c if stage.state.seen&(1<<i) else dim
			draw_circle(p,7,col);draw_circle(p,4,red if i==stage.area else Color("262332"))
			draw_string(font,p+Vector2(-28,-12),Routes.SHORT[i],HORIZONTAL_ALIGNMENT_CENTER,56,10,col)
		label(Vector2(161,245),sigils()+"    重生点："+str(Routes.SHORT[stage.state.checkpoint]),10,c)
		Copper.button(self,font,BACK,"返回  Esc / B",true,true,10)
		Copper.button(self,font,MENU,"保存退出  Q / Y",false,true,10)
		return
	Copper.life(self,font,stage.player.get_hearts(),stage.player.max_life,1.-clampf(stage.player._dash_cd/(stage.player.DASH_DURATION+stage.player.DASH_COOLDOWN),0.,1.))
	Copper.button(self,font,MAP,"巡礼图 / M",false,true,10)
	if not stage.state.won and is_instance_valid(stage.boss):
		var b:Node=stage.boss
		Copper.plate(self,Rect2(137,6,245,31),Color("251b28"))
		label(Vector2(145,19),"绯蝶守廊人",11,c)
		label(Vector2(272,19),"蚀月之誓 Ⅱ" if b.phase==2 else "绯蝶之誓 Ⅰ",10,red)
		Copper.meter(self,Rect2(145,25,228,5),float(b.hp)/maxf(1.,b.max_hp),red)
	else:
		Copper.plate(self,Rect2(137,6,245,22),Color("272331"))
		label(Vector2(147,21),str(Routes.NAMES[stage.area]),12,amber)
		label(Vector2(264,21),sigils(),10,c)
	var action:Dictionary=stage.closest_action()
	if not action.is_empty():Copper.button(self,font,TOUCH_ACT,str(action.text)+" E/RB",true,true,10)
	if stage.tip_left>0. or stage.dead_age>0.:
		Copper.plate(self,Rect2(57,63,366,19),Color("312533"))
		draw_string(font,Vector2(65,77),"断线 · 返回守夜灯" if stage.dead_age>0. else stage.tip,HORIZONTAL_ALIGNMENT_CENTER,350,10,c)
func sigils()->String:
	return ("●" if stage.state.bell else "○")+"钟印　"+("●" if stage.state.sluice else "○")+"潮印"