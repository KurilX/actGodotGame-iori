extends RefCounted
## Data-only move graph interpreter. Compare one frozen observation only at a
## decision boundary, never retarget an active attack. One instance per foe.
const PATH := "res://levels/foe_scores.json"
const SIGNATURE_GAP := 8.2
const CLOSE := 72.0
const FAR := 112.0
static var charts: Array = []
var chart: Dictionary
var cursor := ""
var steps := 0
var limit := 2
var sig_after := 0.0
var previous_phase := 1
var cooldowns: Dictionary = {}
# The existing campaign workbench can author a 2..8 glyph score per phase.
# Edited phases remain useful: play it in capped phrases with a punish window
# between phrases, instead of dropping moves or chaining 8 unbroken attacks.
var custom_scores: Array = []
var custom_offsets := [0,0,0]
var custom_phrase := ""

func bind(zone: int, authored: Array = []) -> void:
	if charts.is_empty(): charts = JSON.parse_string(FileAccess.get_file_as_string(PATH))
	chart = charts[zone]
	custom_scores = authored.duplicate()

static func matches(rule: String, dx: float, air: bool, result: String) -> bool:
	match rule:
		"near","close": return dx <= CLOSE
		"far": return dx >= FAR
		"air": return air
		"evaded","touched","miss": return result == rule
	return rule == "*"

func pick(edges: Array, dx: float, air: bool, result: String, now: float) -> String:
	var fallback := ""
	for edge in edges:
		var id := str(edge[1])
		if not matches(edge[0],dx,air,result): continue
		if fallback.is_empty(): fallback = id
		if float(cooldowns.get(id,0.0)) <= now: return id
	return fallback

func begin(phase: int, cycle: int, now: float, dx: float, air: bool) -> String:
	steps = 0
	limit = 2 if phase == 1 else 3
	custom_phrase = ""
	if custom_scores.size()==3 and custom_scores[phase-1]!=chart.original_chains[phase-1]:
		var phrase := str(custom_scores[phase-1])
		if phrase.length()>=2 and phrase.length()<=8:
			var offset := int(custom_offsets[phase-1])
			custom_phrase = phrase.substr(offset,limit)
			custom_offsets[phase-1] = (offset+custom_phrase.length())%phrase.length()
			previous_phase = phase
			return custom_next()
	var changed := phase != previous_phase
	previous_phase = phase
	if phase > 1 and now >= sig_after and (changed or cycle % 3 == 0):
		sig_after = now + SIGNATURE_GAP
		return enter("S",now)
	return enter(pick(chart.entry,dx,air,"",now),now)

func advance(now: float, dx: float, air: bool, result: String) -> String:
	if cursor=="authored": return custom_next()
	if cursor == "" or steps >= limit:
		cancel()
		return ""
	return enter(pick(chart.nodes[cursor].edges,dx,air,result,now),now)

func enter(id: String, now: float) -> String:
	if id.is_empty():
		cancel()
		return ""
	cursor = id
	steps += 1
	cooldowns[id] = now + 1.55
	return chart.nodes[id].move

func custom_next() -> String:
	if custom_phrase.is_empty():
		cancel()
		return ""
	cursor = "authored"
	steps += 1
	var action := custom_phrase[0]
	custom_phrase = custom_phrase.substr(1)
	return action

func cancel() -> void:
	custom_phrase = ""
	cursor = ""
	steps = 0
