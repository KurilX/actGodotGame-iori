shader_type canvas_item;
render_mode unshaded, blend_disabled;
#include "res://shaders/chapter_light.gdshaderinc"
uniform sampler2D painted_scene : hint_screen_texture, repeat_disable, filter_nearest;

void vertex() {
	map_pixel = (MODEL_MATRIX * vec4(VERTEX,0.0,1.0)).xy;
}

float spill(vec2 uv) {
	vec3 raw=texture(painted_scene,uv).rgb;
	// Picks out authored openings and metal/luminous lips, not dark tiles.
	float y=dot(raw,vec3(.31,.55,.14));
	return smoothstep(halation_cut,halation_cut+.29,y);
}

void fragment() {
	vec3 source=texture(painted_scene,SCREEN_UV).rgb;
	vec3 tone=chapter_response(source,0.0);
	if (atmosphere) {
		// Two narrow crosses in SCREEN_UV, stepped in logical game pixels.
		// One screen copy, one pass, no softened core or time-based shimmer.
		vec2 q=SCREEN_PIXEL_SIZE/clamp(abs(vec2(dFdx(map_pixel.x),dFdy(map_pixel.y))),vec2(.18),vec2(2.0));
		float x=spill(SCREEN_UV+vec2(q.x*3.0,0.0))+spill(SCREEN_UV-vec2(q.x*3.0,0.0));
		float y=spill(SCREEN_UV+vec2(0.0,q.y*2.0))+spill(SCREEN_UV-vec2(0.0,q.y*2.0));
		x+=.48*(spill(SCREEN_UV+vec2(q.x*9.0,0.0))+spill(SCREEN_UV-vec2(q.x*9.0,0.0)));
		y+=.59*(spill(SCREEN_UV+vec2(0.0,q.y*6.0))+spill(SCREEN_UV-vec2(0.0,q.y*6.0)));
		float keep=1.0-smoothstep(.44,.84,dot(source,vec3(.31,.55,.14)))*.80;
		tone+=glare_light.rgb*(x*.021+y*.064)*keep;
	}
	COLOR = vec4(clamp(tone,vec3(0.0),vec3(1.0)),1.0);
}
