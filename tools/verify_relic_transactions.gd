extends SceneTree
var tally := 0
var failed := 0
func _initialize() -> void:
	preload("res://tools/relic_cases.gd").new().check_transactions(_check)
	print("RELIC TRANSACTIONS: ",tally-failed,"/",tally)
	quit(int(failed!=0))
func _check(ok: bool,message: String) -> void:
	tally+=1
	if not ok:
		failed+=1
		printerr("FAIL: ",message)
