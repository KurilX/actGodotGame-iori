extends RefCounted
## Each lord has a signature pattern. These are scheduled as part of a chain,
## so a break during the tell can cancel the pattern before it appears.
const Shot := preload("res://src/enemies/projectile.gd")
const NAMES := ["碎瓷鸣钟","菌丝温床","开炉","霜铃三叠","退潮","日影夹击","红绳结","逆风排阵","焚页","镜光","时针回环","天幕落针"]

static func _bullet(stage: Node,origin: Vector2,dir: Vector2,red: bool,speed: float) -> void:
	var s := Shot.new()
	stage.add_child(s)
	s.spawn(origin,dir,{"speed":speed,"reflectable":not red,"lifetime":5.5})

static func cast(lord: Node2D) -> void:
	var stage: Node2D = lord.level
	var x: float = clampf(lord.target.x,34.0,stage.width-34.0)
	var y: float = stage.ground(x)
	var origin := lord.position-Vector2(0,52)
	var forward := int(lord.facing)
	var furious: bool = lord.phase==3
	match int(lord.zone):
		0:
			for sign_x in [-1,1]:
				_bullet(stage,Vector2(origin.x,y-12),Vector2(sign_x,0),false,124)
				_bullet(stage,Vector2(origin.x,y-54),Vector2(sign_x,0),true,108)
		1:
			for i in range(-2,3):
				stage.danger(lord,x+i*47,30,24,0.45+abs(i)*0.19)
		2:
			for i in 5:
				var col := x+forward*(i-2)*49
				stage.danger(lord,col,41,91,0.47+i*0.14)
		3:
			for i in 3:
				stage.danger(lord,x+[0,58,-58][i],24,174,0.38+i*0.26)
				_bullet(stage,origin,Vector2(forward,-0.4+i*0.54),i==0,131)
		4:
			for i in 6:
				_bullet(stage,Vector2(x-140+56*i,y-154),Vector2(0,1),i%2==0,108+14*(i%3))
		5:
			for side in [-1,1]:
				_bullet(stage,Vector2(x+side*178,y-16),Vector2(-side,0),side==-1,137)
				_bullet(stage,Vector2(x+side*216,y-72),Vector2(-side,0),false,137)
		6:
			stage.danger(lord,x,26,155,0.55)
			for i in [-1,1]:
				stage.danger(lord,x+75*i,38,45,0.9)
				_bullet(stage,Vector2(x+95*i,y-123),Vector2(-i,1),false,104)
		7:
			for i in 5:
				if i==2: continue
				_bullet(stage,Vector2(x-185*forward,y-12-i*30),Vector2(forward,0),i%2==1,148)
		8:
			for i in 6:
				var pos := 83.0+i*90
				stage.danger(lord,pos,51,56,0.39+0.26*(i%2))
		9:
			for i in 5:
				for side in [-1,1]:
					_bullet(stage,Vector2(x+side*168,y-18-i*38),Vector2(-side,0.55),i==2,129)
		10:
			for i in 12:
				var dir := Vector2.from_angle(i*TAU/12.0)
				_bullet(stage,Vector2(x,y-56)+dir*134,-dir.rotated(0.46),i%3==0,107)
		11:
			for i in 7:
				if i==3: continue
				stage.danger(lord,x+(i-3)*54,29,176,0.35+abs(i-3)*0.20)
			for side in [-1,1]:
				_bullet(stage,Vector2(x+side*121,y-19),Vector2(-side,0),false,142)
	if furious and lord.zone>1:
		_bullet(stage,origin,origin.direction_to(lord.target-Vector2(0,16)),false,159)
