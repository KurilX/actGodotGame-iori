extends Node
## Presentation and one-step menu navigation only. Gameplay stays in InputMap.
## Installed last by bootstrap so it observes input before a modal consumes it.
static var pad := false
static var touch := false
static var family := "generic"
static var active_device := -1
static var step_event: InputEvent
static var step := KEY_NONE
var axes := {}
var latched := {}
const ENTER := 0.62
const RELEASE := 0.30
const NAMES := {
	"generic":["南","东","西","北","LB","RB","Start","View"],
	"xbox":["A","B","X","Y","LB","RB","Menu","View"],
	"ps":["X","O","[]","Tri","L1","R1","Options","Share"],
}

static func layout(device_name: String) -> String:
	var n := device_name.to_lower()
	if "playstation" in n or "dualsense" in n or "dualshock" in n or "sony" in n or "ps4" in n or "ps5" in n: return "ps"
	if "xbox" in n or "xinput" in n or "x-box" in n: return "xbox"
	return "generic"

func _device_layout(id: int) -> String:
	if Input.get_connected_joypads().has(id):
		var kind := layout(Input.get_joy_name(id))
		if kind!="generic": return kind
		var info := Input.get_joy_info(id)
		match int(info.get("vendor_id",0)):
			0x054c: return "ps"
			0x045e: return "xbox"
		kind = layout(str(info.get("raw_name","")))
		if kind!="generic": return kind
	if OS.has_feature("web"):
		# Some browsers expose only "Standard Gamepad" to Godot. Read this
		# active slot's display name locally, once, for button labels only.
		var name_js = JavaScriptBridge.eval("(function(){try{var p=navigator.getGamepads()[%d];return p?p.id:''}catch(e){return ''}})()"%id,true)
		if name_js is String: return layout(name_js)
	return "generic"

static func glyph(slot: int) -> String:
	return NAMES[family][slot]

static func navigation(e: InputEvent) -> Key:
	if e is InputEventJoypadMotion: return step if step_event==e else KEY_NONE
	if e is InputEventJoypadButton and e.pressed:
		return {JOY_BUTTON_DPAD_UP:KEY_UP, JOY_BUTTON_DPAD_DOWN:KEY_DOWN,
			JOY_BUTTON_DPAD_LEFT:KEY_LEFT, JOY_BUTTON_DPAD_RIGHT:KEY_RIGHT}.get(e.button_index,KEY_NONE)
	return KEY_NONE

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_clear()
	Input.joy_connection_changed.connect(_connection)

func _exit_tree() -> void:
	step_event = null

func _clear() -> void:
	active_device = -1
	pad = false
	touch = false
	family = "generic"
	step_event = null
	step = KEY_NONE
	axes.clear()
	latched.clear()

func _reset_controls() -> void:
	get_tree().call_group("controller_ui","_controller_reset")

func _connection(id: int,connected: bool) -> void:
	axes.erase(id)
	latched.erase(id)
	if not connected and id==active_device:
		_clear()
		_reset_controls()

func _notification(what: int) -> void:
	if what==NOTIFICATION_APPLICATION_FOCUS_OUT and is_inside_tree():
		_clear()
		_reset_controls()

func _input(e: InputEvent) -> void:
	step_event = null
	step = KEY_NONE
	var is_pad := false
	if e is InputEventJoypadMotion:
		if e.axis not in [JOY_AXIS_LEFT_X,JOY_AXIS_LEFT_Y]: return
		var v: Vector2 = axes.get(e.device,Vector2.ZERO)
		v[e.axis] = e.axis_value
		axes[e.device] = v
		var magnitude := maxf(absf(v.x),absf(v.y))
		if magnitude<=RELEASE: latched.erase(e.device)
		if magnitude<ENTER: return
		if not latched.has(e.device):
			latched[e.device] = true
			step_event = e
			step = (KEY_RIGHT if v.x>0 else KEY_LEFT) if absf(v.x)>absf(v.y) else (KEY_DOWN if v.y>0 else KEY_UP)
		is_pad = true
	elif e is InputEventJoypadButton and e.pressed: is_pad = true
	elif e is InputEventKey and e.pressed and not e.echo: pass
	elif e is InputEventScreenTouch and e.pressed: pass
	elif e is InputEventMouseButton and e.device!=InputEvent.DEVICE_ID_EMULATION and e.pressed: pass
	elif e is InputEventMouseMotion and e.device!=InputEvent.DEVICE_ID_EMULATION and e.relative.length()>=2: pass
	else: return
	var is_touch := e is InputEventScreenTouch
	if is_pad==pad and is_touch==touch and (not pad or e.device==active_device): return
	var previous := active_device
	pad = is_pad
	touch = is_touch
	active_device = e.device if pad else -1
	family = _device_layout(e.device) if pad else "generic"
	if previous!=-1: _reset_controls()
	get_tree().call_group("controller_ui","queue_redraw")
