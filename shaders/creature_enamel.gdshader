shader_type canvas_item;
render_mode unshaded;
#include "res://shaders/chapter_light.gdshaderinc"
uniform vec4 shell_dark : source_color;
uniform vec4 shell_mid : source_color;
uniform vec4 shell_high : source_color;
uniform vec4 glazing : source_color;
uniform int family;
uniform float relief_scale = 1.0;
uniform float authored_ink = 0.0;
uniform float cold_contour = 0.0;
varying vec4 gameplay_tint;

void vertex() {
	map_pixel = (MODEL_MATRIX*vec4(VERTEX,0.0,1.0)).xy;
	gameplay_tint=COLOR;
}

float cell_hash(vec2 p) {
	vec3 h=fract(vec3(p.xyx)*vec3(.1031,.1030,.0973));
	h+=dot(h,h.yzx+33.33);
	return fract((h.x+h.y)*h.z);
}

void fragment() {
	vec4 src=texture(TEXTURE,UV);
	float y=dot(src.rgb,vec3(.25,.59,.16));
	vec2 uv_step=TEXTURE_PIXEL_SIZE;
	// Texture coordinates, not scene coordinates: the engraving stays on each
	// pose and mirrors with it. Keep the original alpha and one-pixel silhouette.
	vec2 texel=floor(UV/uv_step);
	vec2 p=floor(texel/max(.8,relief_scale)); // large boss plates carry larger engravings
	vec4 above=texture(TEXTURE,UV-vec2(0.0,uv_step.y));
	vec4 beside=texture(TEXTURE,UV-vec2(uv_step.x,0.0));
	float th=dot(above.rgb,vec3(.25,.59,.16));
	float si=dot(beside.rgb,vec3(.25,.59,.16));
	float edge=max(1.0-above.a,(1.0-beside.a)*.7);
	float ridge=clamp((y-max(th,si))*.92,0.0,.32);
	float shell=smoothstep(.10,.46,y);
	vec3 ramp=mix(shell_dark.rgb,shell_mid.rgb,smoothstep(.035,.58,y));
	ramp=mix(ramp,shell_high.rgb,smoothstep(.45,.92,y));
	float chroma=max(src.r,max(src.g,src.b))-min(src.r,min(src.g,src.b));
	// Luminous eyes, flower cores and molten seams retain their own identity.
	float emissive=smoothstep(.34,.74,chroma)*smoothstep(.42,.76,y);
	float unlit=1.0-smoothstep(.055,.21,y);
	// Existing gilt on insignia and eyes stays a separate warm material instead
	// of becoming the same enamel as the armor, especially on porcelain bosses.
	float brass=smoothstep(.02,.17,src.r-src.b)*smoothstep(.15,.52,src.g);
	float accent=max(emissive,brass*.64);
	vec3 body=mix(ramp,src.rgb,.17+.53*accent+.26*unlit);
	if (family==0 || family==2) {
		vec3 patina=mix(vec3(.47,.37,.23),vec3(1.0,.81,.53),smoothstep(.19,.81,y));
		body=mix(body,patina,brass*.66);
	}
	float grain=0.0;
	if (family==0) { // ceramic + ice: fine stepped crazing; thick enamel highlights.
		float k=mod(p.x+floor(p.y*.55)+3.0*step(6.0,mod(p.y,13.0)),19.0);
		float branch=mod(p.y+floor(p.x*.72),14.0);
		float crack=(1.0-step(1.0,k))*step(3.0,branch);
		float fork=(1.0-step(1.0,branch))*step(k,6.0);
		float enamel_edge=(1.0-step(1.0,abs(k-2.0)))*step(4.0,branch);
		grain=-.39*max(crack,fork)+.21*enamel_edge;
	} else if (family==1) { // copper/sand: pressed plates and a short raised rivet.
		float x=mod(p.x+floor(p.y/8.0)*4.0,13.0), v=mod(p.y,8.0);
		grain= -.35*(1.0-step(1.0,v)) + .13*(1.0-step(1.0,abs(v-2.0)));
		grain+=.40*step(x,1.0)*step(3.0,v)*step(v,4.0)-.30*step(x,2.0)*(1.0-step(1.0,abs(v-5.0)));
	} else if (family==2) { // crystal/glass: paired cuts, face then a fine specular edge.
		float x=mod(p.x+floor(p.y*.57),14.0);
		float v=mod(p.y-floor(p.x*.31),13.0);
		grain=.23*step(x,4.0)*step(3.0,v)-.30*step(9.0,x)*step(v,10.0)+.24*step(x,.5)*step(v,8.0);
	} else if (family==3) { // woodland/flowers: growth bands and vein branches.
		float v=mod(p.y+floor(abs(mod(p.x,16.0)-8.0)*.55),10.0);
		grain=.21*step(v,1.0)-.24*step(8.0,v)+.11*(cell_hash(floor(p/3.0))-.5);
	} else { // paper, wet stone: smaller discontinuous grain.
		grain=(cell_hash(floor(p/vec2(5.0,3.0)))-.5)*.34;
		grain+=.12*step(mod(p.y+floor(p.x/6.0),7.0),.5);
	}
	float visible_relief=smoothstep(.12,.32,y)*(1.0-accent*.84)*(1.0-edge*.76);
	body+=glazing.rgb*max(grain,0.0)*visible_relief;
	body*=1.0+min(grain,0.0)*visible_relief;
	body+=glazing.rgb*(ridge*.32 + edge*.095)*shell*(.5+UV.y*.4);
	// Do not brighten back outlines. Apply original tell/flash modulation last.
	body=mix(body,src.rgb*.63,unlit*.78);
	// Repainted actors already carry authored ink, accents and plate edges.
	// Overlay the chapter's material on mids; don't print it through the face.
	float hold = max(.90*unlit,max(.68*accent,.78*edge));
	body=mix(body,src.rgb,authored_ink*(.62+.38*hold));
	vec3 color=chapter_response(body,1.0);
	if(spatial_stage && cold_contour>0.0){
		// Preserve the painted ink against snowy windows. Fade toward a cool ink ONLY
		// on the first opaque texel; do not repaint faces, emissive eyes or hurt flashes.
		float nb=min(min(above.a,beside.a),min(texture(TEXTURE,UV+vec2(uv_step.x,0.)).a,texture(TEXTURE,UV+vec2(0.,uv_step.y)).a));
		float border=(1.-smoothstep(.02,.80,nb))*smoothstep(.44,.90,src.a);
		float inked=(1.-smoothstep(.20,.74,y))*(1.-emissive*.80);
		vec3 trim=mix(src.rgb*.47,shell_dark.rgb,.27);
		color=mix(color,min(color,trim),border*inked*cold_contour);
	}
	COLOR=vec4(color,src.a)*gameplay_tint;
}
