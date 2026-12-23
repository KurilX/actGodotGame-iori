shader_type canvas_item;
render_mode unshaded;
// Optical finish of the chamber's transparent plate only, not a screen copy.
uniform vec4 shadow_tone : source_color;
uniform vec4 light_tone : source_color;
uniform float bloom_strength = .24;
uniform float saturation = .93;
float lum(vec3 c){return dot(c,vec3(.26,.62,.12));}
vec3 shoulder(sampler2D art,vec2 q){
	vec4 p=texture(art,clamp(q,vec2(.001),vec2(.999)));
	return p.rgb*smoothstep(.43,.81,lum(p.rgb))*p.a;
}
void fragment(){
	vec4 src=texture(TEXTURE,UV);
	vec2 p=TEXTURE_PIXEL_SIZE;
	float y=lum(src.rgb);
	vec3 glow=(shoulder(TEXTURE,UV+p*vec2(3.,1.))+shoulder(TEXTURE,UV-p*vec2(3.,1.))+
		shoulder(TEXTURE,UV+p*vec2(-2.,3.))+shoulder(TEXTURE,UV-p*vec2(-2.,3.)))*.185;
	glow+=(shoulder(TEXTURE,UV+p*vec2(7.,0.))+shoulder(TEXTURE,UV-p*vec2(7.,0.)))*.13;
	vec3 c=mix(vec3(y),src.rgb,saturation);
	float toe=1.-smoothstep(.06,.50,y);
	float mids=smoothstep(.08,.35,y)*(1.-smoothstep(.60,.94,y));
	float hi=smoothstep(.38,.80,y);
	c*=.85+.23*smoothstep(.08,.60,y);
	c+=shadow_tone.rgb*toe*.044+light_tone.rgb*mids*.031;
	c+=glow*(vec3(.65)+light_tone.rgb*.47)*bloom_strength*(1.-hi*.32);
	c=mix(c,vec3(1.)-exp(-c*1.65),hi*.18);
	c*=1.-.10*smoothstep(.12,.5,dot(UV-vec2(.5),UV-vec2(.5)));
	COLOR=vec4(clamp(c,vec3(0),vec3(1)),src.a);
}
