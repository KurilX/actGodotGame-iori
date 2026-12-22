extends Camera2D
var power := 0.0
var duration := 0.0
var age := 0.0
var aim := 0.0
var allow_shake := true:
	set(value):
		allow_shake = value
		if not value:
			power = 0
			duration = 0
			age = 0
			offset = Vector2.ZERO

func shake(amount: float, seconds: float) -> void:
	if not allow_shake: return
	power = maxf(power*(1.0-age/maxf(duration,0.001)),amount)
	duration = seconds
	age = 0

func _physics_process(delta: float) -> void:
	age = minf(duration,age+delta)
	var k := power * pow(1.0-age/maxf(duration,0.001),2)
	offset = Vector2(sin(age*147+1),cos(age*182+1))*k
	var actor := get_parent() as CharacterBody2D
	aim = lerpf(aim,clampf(actor.velocity.x*0.25,-38,38),1-exp(-6*delta))
	position = Vector2(roundf(aim),-63)
