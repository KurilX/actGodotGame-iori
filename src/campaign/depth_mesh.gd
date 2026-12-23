extends RefCounted
## Mesh-only rendering, generated from existing geology. No collision objects.
var points:=PackedVector3Array()
var normals:=PackedVector3Array()
var tags:=PackedColorArray()

func vertex(p: Vector3, n: Vector3, color: Color) -> void:
	points.push_back(p)
	normals.push_back(n)
	tags.push_back(color)

func face(a: Vector3, b: Vector3, c: Vector3, d: Vector3, n: Vector3, tag: Color) -> void:
	vertex(a,n,tag);vertex(b,n,tag);vertex(c,n,tag)
	vertex(a,n,tag);vertex(c,n,tag);vertex(d,n,tag)

func volume(r: Rect2, front: float, rear: float, tint: Color, back:=false) -> void:
	if r.size.x<.25 or r.size.y<.25 or front-rear<.25:return
	var l:=r.position.x;var rr:=r.end.x
	var high:=-r.position.y;var low:=-r.end.y
	var a:=Vector3(l,high,front);var b:=Vector3(rr,high,front)
	var c:=Vector3(rr,low,front);var d:=Vector3(l,low,front)
	var e:=Vector3(l,high,rear);var f:=Vector3(rr,high,rear)
	var g:=Vector3(rr,low,rear);var h:=Vector3(l,low,rear)
	face(a,b,c,d,Vector3.BACK,tint)
	face(e,f,b,a,Vector3.UP,tint.lightened(.06))
	face(d,c,g,h,Vector3.DOWN,tint.darkened(.20))
	face(e,a,d,h,Vector3.LEFT,tint)
	face(b,f,g,c,Vector3.RIGHT,tint)
	if back:face(f,e,h,g,Vector3.FORWARD,tint)

func make(mat: Material) -> MeshInstance3D:
	var mesh:=ArrayMesh.new()
	var data:=[];data.resize(Mesh.ARRAY_MAX)
	data[Mesh.ARRAY_VERTEX]=points
	data[Mesh.ARRAY_NORMAL]=normals
	data[Mesh.ARRAY_COLOR]=tags
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,data)
	var node:=MeshInstance3D.new()
	node.mesh=mesh
	node.material_override=mat
	node.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return node
