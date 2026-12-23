shader_type canvas_item;
render_mode unshaded;
varying float floor_depth;
varying vec4 ink;
void vertex(){ floor_depth=VERTEX.y; ink=COLOR; }
void fragment(){
	float pen=smoothstep(1.,15.,max(0.,-floor_depth));
	vec2 k=TEXTURE_PIXEL_SIZE*(.7+2.3*pen);
	float a=texture(TEXTURE,UV).a*.50+.25*texture(TEXTURE,UV+k).a+.25*texture(TEXTURE,UV-k).a;
	COLOR=vec4(ink.rgb,a*ink.a*(1.-.50*pen));
}