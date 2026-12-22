shader_type canvas_item;
render_mode unshaded, blend_disabled;
#include "res://shaders/chapter_light.gdshaderinc"
uniform sampler2D painted_scene : hint_screen_texture, repeat_disable, filter_nearest;

void vertex() {
	map_pixel = (MODEL_MATRIX * vec4(VERTEX,0.0,1.0)).xy;
}

void fragment() {
	COLOR = vec4(chapter_response(texture(painted_scene,SCREEN_UV).rgb,0.0),1.0);
}
