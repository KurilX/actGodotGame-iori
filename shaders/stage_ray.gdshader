shader_type spatial;
render_mode unshaded, cull_disabled, blend_add, depth_draw_never, shadows_disabled;
uniform vec4 shaft_color : source_color;
varying float haze;
varying vec3 stone_point;
void vertex() {
	haze = COLOR.a;
	stone_point=(MODEL_MATRIX*vec4(VERTEX,1.0)).xyz;
}
void fragment() {
	vec2 uv=floor(stone_point.xy*0.65);
	float nap=fract(sin(dot(uv,vec2(17.79,143.71)))*1699.42);
	ALBEDO=shaft_color.rgb;
	ALPHA=haze*(0.80+0.31*nap);
}
