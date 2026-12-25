extends RefCounted
## Central roster used by region placement, including the three original tiers.
const ALL := ["sexton","moth","censer","scribe","hound","reliquary","chorister","gargoyle","lodestar","lamplighter"]
static func create(id:String) -> CharacterBody2D:
	assert(id in ALL, "Unknown bloodmoon creature: "+id)
	var path:="res://src/bloodmoon/region_foe.gd"
	if id in ["scribe","hound","reliquary","chorister"]:path="res://src/bloodmoon/vespers_middle.gd"
	if id in ["gargoyle","lodestar","lamplighter"]:path="res://src/bloodmoon/vespers_high.gd"
	var ctor:Script=load(path)
	return ctor.new() as CharacterBody2D
