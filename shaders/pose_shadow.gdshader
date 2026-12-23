shader_type canvas_item;
render_mode unshaded;
uniform vec2 wall_limits=vec2(-100000.,100000.);
uniform vec4 pigment : source_color=vec4(.048,.056,.095,1.);
uniform float opacity=.70;
varying vec2 floor_xy;
void vertex(){floor_xy=VERTEX;}
void fragment(){
	float pen=smoothstep(1.,15.,max(0.,-floor_xy.y));
	vec2 k=TEXTURE_PIXEL_SIZE*(.7+2.3*pen);
	float a=texture(TEXTURE,UV).a*.50+.25*texture(TEXTURE,UV+k).a+.25*texture(TEXTURE,UV-k).a;
	float clipx=step(wall_limits.x,floor_xy.x)*(1.-step(wall_limits.y,floor_xy.x));
	COLOR=vec4(pigment.rgb,a*opacity*(1.-.50*pen)*clipx);
}
