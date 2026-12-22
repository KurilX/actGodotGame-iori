shader_type canvas_item;
render_mode unshaded;
#include "res://shaders/chapter_light.gdshaderinc"
varying vec4 gameplay_tint;

void vertex() {
	map_pixel = (MODEL_MATRIX * vec4(VERTEX,0.0,1.0)).xy;
	gameplay_tint = COLOR;
}

void fragment() {
	vec4 art = texture(TEXTURE,UV);
	vec3 c = chapter_response(art.rgb,1.0);
	// Apply vertex modulation *after* the grade. Hit flashes above unity and
	// i-frame opacity still use exactly the values the combat code writes.
	COLOR = vec4(c,art.a)*gameplay_tint;
}
