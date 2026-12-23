extends SceneTree
## Runs through the real campaign boot. Use GL Compatibility for pose and plate
## checks; the CI headless variant still checks room, tier, and sprite bindings.
var checks:=0
var errors:=0
func check(ok:bool,what:String)->void:
	checks+=1
	if not ok:errors+=1;printerr("FAIL WEATHER: ",what)
func _initialize()->void:run.call_deferred()
func tick()->void:
	for i in 4:await physics_frame
func run()->void:
	var game=load("res://scenes/bootstrap.tscn").instantiate()
	root.add_child(game);game.preview=true
	var rendered:=DisplayServer.get_name()!="headless"
	var keys:Dictionary={}
	for z in 12:
		for room in [0,3]:
			game._campaign_room(z,room)
			var s=game._room
			if game.journal.page!="":game.journal.close()
			var w=s.weather
			check(w.climate[0]==w.PROFILES[z][0] and w.cells.size()>0,"authored air volume "+str(z))
			keys[w.climate[0]]=true
			var feet:Vector2=s.player.global_position
			var k=s.player.get_node("ContactPrint")
			check(k.sprite==s.player.get_node("Visual/AnimatedSprite2D"),"hero pose source")
			if room==3:check(s.boss.get_node("ContactPrint").sprite==s.boss.body,"boss pose source")
			var doors:int=s.exits.size()
			s.eye.allow_shake=false;var initial:float=w.clk
			w._process(.2);check(w.clk==initial,"reduced motion static")
			s.lighting.set_grade(1)
			check(not w.is_processing() and not w.visible and not k.silhouette.visible,"soft skips optical weather and silhouette")
			s.lighting.set_grade(0)
			check(not w.visible and not s.stage_depth.studio and not k.cast_light,"off no new pass")
			s.lighting.set_grade(2)
			check(w.visible and w.is_processing() and k.cast_light,"on rebinds both")
			check(s.player.global_position==feet and s.exits.size()==doors,"render switch never alters gameplay")
			if rendered:
				check(s.stage_depth.plate.material.shader.resource_path.ends_with("chamber_print.gdshader"),"optical plate below combat")
			await process_frame
	check(keys.size()==12,"twelve chapter signatures")
	game._campaign_room(3,0)
	var s=game._room
	var hero=s.player
	if game.journal.page!="":game.journal.close()
	s.set_physics_process(false);hero.set_physics_process(false)
	var spot:Vector2=s.anchor("west")+Vector2(14,-1)
	hero.global_position=Vector2(spot.x,s.ground(spot.x,spot.y)-.35)
	var fixture:Vector2=hero.global_position+Vector2(-72,-88)
	if rendered:
		s.lighting.shadow_field.clear()
		s.lighting.shadow_field.add(fixture,220.,1.)
	s.eye.reset_smoothing();s.eye.force_update_scroll()
	await tick()
	var k=hero.get_node("ContactPrint")
	check(k.visible,"ice terrace contact")
	if rendered:
		check(k.silhouette.visible and k.silhouette.projected.size()==4,"visible silhouette on real support")
		var base:float=k.global_position.y
		var strength:float=k.strength
		hero.position.y-=36;await tick()
		check(k.visible and k.silhouette.visible and absf(k.global_position.y-base)<1. and k.strength<strength,"jump projected onto platform, weaker")
		var points=k.silhouette.projected.duplicate()
		k.silhouette.refresh(36,Vector3(.51,-.21,.8),k.bounds,.6)
		var right_rect:=Rect2(k.silhouette.projected[0],Vector2.ZERO)
		for p in k.silhouette.projected:right_rect=right_rect.expand(p)
		k.silhouette.refresh(36,Vector3(-.51,-.21,.8),k.bounds,.6)
		var left_rect:=Rect2(k.silhouette.projected[0],Vector2.ZERO)
		for p in k.silhouette.projected:left_rect=left_rect.expand(p)
		check(right_rect.get_center().x-left_rect.get_center().x>20.,"footprint responds to light direction")
		var clipped:=true
		for p:Vector2 in k.silhouette.clipped:clipped=clipped and p.x>=k.bounds.x-.001 and p.x<=k.bounds.y+.001
		check(clipped,"silhouette clips to same support")
		check(points.size()==4 and k.silhouette.tex!=null,"reuses displayed animation frame")
	game.audio.shutdown();game.queue_free()
	for i in 6:await process_frame
	print("BIOME LIGHT ",checks," checks, ",errors," failures; actual renderer=",rendered)
	quit(1 if errors else 0)
