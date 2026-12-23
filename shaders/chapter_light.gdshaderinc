#include "res://shaders/stage_occlusion.gdshaderinc"
// Canvas coordinates, not screen coordinates: reflected light doesn't slide when the camera pans.
uniform vec4 sky_ink : source_color;
uniform vec4 key_light : source_color;
uniform vec4 ground_bounce : source_color;
uniform vec2 bed_range;
uniform vec2 pool_a;
uniform vec2 pool_b;
// Sconce in the nearest modeled recess, evaluated in world units for scenery and sprites.
uniform vec2 set_key = vec2(-99999.0);
uniform float exposure = 1.0;
uniform bool atmosphere = false;
uniform vec4 glare_light : source_color;
uniform float halation_cut = .29;
varying vec2 map_pixel;

float lamp_weight(vec2 pos, vec2 center) {
	vec2 d = (pos-center)*vec2(0.0062,0.0084);
	return 1.0-smoothstep(0.0,1.0,dot(d,d));
}

vec3 chapter_response(vec3 raw, float actor) {
	float y = dot(raw,vec3(.25,.59,.16));
	float depth = smoothstep(bed_range.x,bed_range.y,map_pixel.y);
	float pool = max(lamp_weight(map_pixel,pool_a),lamp_weight(map_pixel,pool_b));
	vec2 ray=map_pixel-set_key;
	float practical=lamp_weight(map_pixel,set_key)*smoothstep(-20.0,54.0,ray.x*.40+ray.y);
	pool=max(pool,practical*.90);
	float key = clamp(.12+.58*(1.0-depth)+.42*pool,0.0,1.0);
	// Chromatic shadows, luminous midtones and reflected ground. Preserve hue/emissives;
	// do not tint the entire screen with a flat multiply or lift black outlines to grey.
	vec3 tint = mix(ground_bounce.rgb,key_light.rgb,key);
	float chroma = mix(.82,.81,actor);
	vec3 c = mix(vec3(y),raw,chroma);
	float diffuse = smoothstep(.03,.5,y);
	float ink_weight = 1.0-smoothstep(.11,.55,y);
	c = c*(1.0-.12*ink_weight)+sky_ink.rgb*(ink_weight*.27);
	vec3 white = tint/max(dot(tint,vec3(.25,.59,.16)),.18);
	c *= mix(vec3(1.0),white,mix(.41,.54,actor));
	c *= (exposure + .15*key-.032*depth)*mix(1.0,.94,actor);
	// Ease off original white garments without losing their lift / face readability.
	c = mix(c,c/(1.0+.23*max(c-.48,vec3(0.0))),diffuse*mix(.76,.96,actor));
	if (atmosphere) {
		// Separate near stone from dark patterned recesses while keeping the
		// high palette in check. Avoid crushing the original near-black outline.
		float headroom=smoothstep(.09,.37,y)*(1.0-smoothstep(.50,.9,y));
		float bright=smoothstep(.09,.70,y);
		float low=(1.0-smoothstep(.065,.53,y))*smoothstep(.012,.11,y);
		vec3 light_norm=glare_light.rgb/max(dot(glare_light.rgb,vec3(.25,.59,.16)),.25);
		c*=1.0+headroom*(.24+.20*pool)-.14*low*depth;
		c=mix(c,c*light_norm,.24*bright*key);
		c+=glare_light.rgb*headroom*(.030+.035*pool)*(1.0-actor*.63);
		c+=ground_bounce.rgb*low*.030;
		c+=key_light.rgb*practical*headroom*.115;
	}
	if (spatial_stage && actor>0.5) {
		// Receive the physical sconce, with actual opaque terrain segments between
		// the sprite and source. Damage flashes are still applied after this.
		float direct=stage_beam(map_pixel);
		float sprite_mid=smoothstep(0.04,0.42,y)*(1.0-smoothstep(0.73,0.94,y));
		c*=mix(0.83,1.08,direct);
		c+=key_light.rgb*direct*sprite_mid*0.17;
	}
	return clamp(c,vec3(0.0),vec3(1.0));
}
