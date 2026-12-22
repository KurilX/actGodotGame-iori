extends RefCounted

const PATH := "res://levels/thread.json"
const REWARDS := [
	"贯穿织  ·  轻轻轻重射出穿透光束",
	"补幕  ·  重轻重命中回复一心",
	"踏线  ·  空中再跳，织出短暂的落脚点",
	"雪遁  ·  完美闪避后立刻刷新闪避",
	"潮返  ·  弹反的飞弹伤害提高至四倍",
	"坠日  ·  空中重击落地时震开近敌",
	"红结  ·  轻击第四段命中返还闪避",
	"风翼  ·  空中闪避后恢复一次踏线",
	"回卷  ·  补幕的冷却缩短至五秒",
	"镜锋  ·  返照可破开周身敌人的架势",
	"留时  ·  返照的输入时间延至一秒",
	"天缝  ·  推开右侧的门，回到黎明"
]
const STEP := 88
const BASE := 288
static var regions: Array = []

static func zone(index: int) -> Dictionary:
	if regions.is_empty():
		regions = JSON.parse_string(FileAccess.get_file_as_string(PATH))
	return regions[index]

static func texture(id: int, role: int) -> Texture2D:
	var sheet := "lords" if role == 3 else "mob%d" % role
	return load("res://art/thread/%s_%02d.png" % [sheet,id])

static func backdrop(index: int) -> AtlasTexture:
	var atlas := AtlasTexture.new()
	atlas.atlas = load("res://art/thread/sky%d.png" % (1+int(index/4)))
	var size := atlas.atlas.get_size()*0.5
	atlas.region = Rect2((Vector2(index%2,int(index/2)%2)*size).ceil()+Vector2(2,2),size.floor()-Vector2(4,4))
	return atlas

static func count(mask: int) -> int:
	var n := 0
	for i in 12:
		if mask & (1 << i): n += 1
	return n

static var atlas_data: Dictionary = {}

static func atlas() -> Dictionary:
	if atlas_data.is_empty():
		atlas_data = JSON.parse_string(FileAccess.get_file_as_string("res://levels/campaign_atlas.json"))
	return atlas_data

static func field(z: int,r: int) -> Dictionary:
	return atlas().rooms[z*4+r]
