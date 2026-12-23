shader_type canvas_item;
render_mode unshaded;
// Only the modeled middle plane is compressed; original sprite faces, white
// hit flashes, room lamps, door glyphs and HUD retain their authored contrast.
uniform float shoulder = 0.67;
uniform float haze : hint_range(0.0,1.0) = 0.14;
void fragment() {
	vec3 ink = COLOR.rgb;
	float hi = max(ink.r,max(ink.g,ink.b));
	float head=max(hi-0.27,0.0);
	float roll=0.27+head/(1.0+head/max(0.01,shoulder-0.27));
	ink*=min(1.0,roll/max(hi,0.0001));
	float value=dot(ink,vec3(0.26,0.58,0.16));
	COLOR=vec4(mix(ink,vec3(value),haze),COLOR.a);
}
