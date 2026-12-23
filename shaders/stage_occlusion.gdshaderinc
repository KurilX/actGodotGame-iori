// Same world-pixel light for both the 3D stage and sprite response.
uniform bool spatial_stage = false;
uniform vec2 room_key_xy = vec2(-999999.0,0.0);
uniform vec4 room_shutters[6];
float shutter_hit(vec2 a,vec2 b,vec4 r) {
	vec2 step_v=b-a;
	vec2 safe=sign(step_v+vec2(0.00001))*max(abs(step_v),vec2(0.0001));
	vec2 lo=(r.xy-a)/safe;
	vec2 hi=(r.zw-a)/safe;
	vec2 first=min(lo,hi), last=max(lo,hi);
	float entry=max(first.x,first.y);
	float exit=min(last.x,last.y);
	float pass_through=min(exit,0.98)-max(entry,0.035);
	return smoothstep(0.0,0.040,pass_through);
}
float stage_beam(vec2 xy) {
	vec2 ray=xy-room_key_xy;
	if (abs(ray.x)>192.0 || abs(ray.y)>182.0) {return 0.0;}
	vec2 q=ray*vec2(0.0063,0.0077);
	float beam=1.0-smoothstep(0.04,1.0,dot(q,q));
	float block=0.0;
	for (int i=0;i<6;i++){
		block=max(block,shutter_hit(room_key_xy,xy,room_shutters[i]));
	}
	return beam*(1.0-0.81*block);
}
