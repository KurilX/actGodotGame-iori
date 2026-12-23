shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled;
#include "res://shaders/stage_occlusion.gdshaderinc"

uniform vec4 base_color : source_color = vec4(0.25,0.34,0.45,1);
uniform vec4 key_color : source_color = vec4(0.66,0.81,0.94,1);
uniform vec4 fill_color : source_color = vec4(0.19,0.30,0.43,1);
uniform vec4 deep_color : source_color = vec4(0.04,0.08,0.15,1);
uniform int family = 0;
uniform int chapter = 0;
uniform vec4 stone_color : source_color = vec4(0.18,0.21,0.24,1);
uniform vec4 rim_color : source_color = vec4(0.50,0.62,0.72,1);
uniform bool process_model = false;
uniform float material_value = 1.0;
varying vec3 xyz;
varying vec3 normal_ws;
varying vec3 tags;

void vertex() {
	xyz=(MODEL_MATRIX*vec4(VERTEX,1.0)).xyz;
	normal_ws=normalize(MODEL_NORMAL_MATRIX*NORMAL);
	tags=COLOR.rgb;
}
float grain_at(vec2 q) {
	return fract(sin(dot(q,vec2(89.33,197.19)))*533.77);
}
// A bounded three-column lattice gives the mine true irregular flat facets,
 // instead of placing the copper room's mortar texture over purple stone.
vec2 crystals(vec2 p) {
	vec2 q=p*vec2(.075,.049);
	q.x+=q.y*.72;
	vec2 origin=floor(q), inner=fract(q);
	float first=20.0, second=20.0, id=0.0;
	for(int j=-1;j<=1;j++) {
		for(int i=-1;i<=1;i++) {
			vec2 nb=vec2(float(i),float(j));
			vec2 seed=origin+nb;
			vec2 rnd=vec2(grain_at(seed+vec2(12.5,0)),grain_at(seed+vec2(0,35.9)));
			vec2 step_v=nb+0.15+0.70*rnd-inner;
			float d=dot(step_v,step_v);
			if (d<first){second=first;first=d;id=grain_at(seed+vec2(17.0));}
			else {second=min(second,d);}
		}
	}
	return vec2(id,second-first);
}
void fragment() {
	vec3 n=normalize(normal_ws);
	vec2 floor_uv=vec2(xyz.x,xyz.z);
	vec2 vertical_uv=(abs(n.x)>0.5) ? vec2(xyz.z,xyz.y) : xyz.xy;
	vec2 p=(abs(n.y)>0.5)?floor_uv:vertical_uv;
	vec2 tile=vec2(family==1?32.0:24.0,family==2?26.0:13.0);
	vec2 tile_xy=vec2(p.x+floor(p.y/tile.y)*tile.x*0.45,p.y);
	vec2 box=mod(tile_xy,tile);
	float ink=grain_at(floor(tile_xy/tile));
	float seams=max(1.0-smoothstep(0.32,0.95,box.x),1.0-smoothstep(0.32,0.95,box.y));
	float bevel=max(1.0-smoothstep(0.0,1.5,abs(box.x-2.0)),1.0-smoothstep(0.0,1.2,abs(box.y-2.0)));
	float fiber=grain_at(floor(p*0.66))*0.09;
	float motif=0.0;
	float luminous_vein=0.0;
	if (chapter==2) {
		// Blackened industrial plates + a folded return and repeatable countersunk
		// rivets. The gaps shadow down, highlights lie to the upper-left.
		vec2 panel=mod(p+vec2(floor(p.y/31.0)*9.0,0),vec2(54.0,31.0));
		vec2 corner=min(panel,vec2(54.0,31.0)-panel);
		seams=1.0-smoothstep(.75,2.7,min(corner.x,corner.y));
		float ring=length(corner-vec2(5.8,5.4));
		bevel=(1.0-smoothstep(0.55,2.0,abs(ring-2.3)))*0.63;
		bevel+=.30*(1.0-smoothstep(0.45,1.80,abs(corner.y-4.3)));
		motif=sin(p.y*.61+.31*sin(p.x*.42))*.062 + smoothstep(.30,.98,grain_at(floor(p/22.0)))*.14;
	} else if (chapter==9 || chapter==10) {
		vec2 crystal=crystals(p);
		ink=crystal.x;
		seams=(1.0-smoothstep(.003,.066,crystal.y))*.36;
		bevel=(1.0-smoothstep(.018,.084,crystal.y))*smoothstep(.57,.91,ink);
		luminous_vein=bevel*0.18;
		motif=(step(.62,ink)-.46)*.23;
	} else if (family==1) {
		float rivet=1.0-smoothstep(0.71,1.8,length(box-vec2(4.0,3.8)));
		bevel=0.7*bevel+0.82*rivet;
	} else if (family==2) {
		float scrim=mod(p.x+2.0*p.y,29.0);
		bevel=max(bevel*0.58,(1.0-smoothstep(0.0,1.1,abs(scrim-10.0)))*smoothstep(0.43,0.9,ink));
	} else if (family==3) {
		seams*=0.35+0.32*ink;
		bevel*=0.62+0.4*sin(p.x*0.13+sin(p.y*0.17));
	}
	float bright=clamp(dot(n,normalize(vec3(-0.43,0.54,0.66))),0.0,1.0);
	float lambert=mix(0.58,1.15,bright);
	float distance_veil=smoothstep(29.0,313.0,max(0.0,-xyz.z));
	float key=stage_beam(vec2(xyz.x,-xyz.y));
	float spot=pow(max(0.0,dot(n,normalize(vec3(-0.35,0.47,0.80)))),0.8)*key;
	vec3 base=base_color.rgb;
	if (!process_model) {
		base=mix(base,stone_color.rgb,0.61*smoothstep(.17,.57,tags.b));
		base*=mix(0.37,1.31,tags.r);
		base=mix(base,rim_color.rgb,tags.g*0.25);
		base*=1.0+0.19*ink-0.28*seams+0.24*bevel+fiber+motif;
		// Emerges only on fixtures, never on the whole wall.
		base+=key_color.rgb*max(0.0,tags.g-.60)*.73;
	}
	else {
		base*=material_value*(0.63+0.14*ink+fiber);
	}
	vec3 local_key=chapter==2?mix(key_color.rgb,vec3(1.0,.49,.19),.52*smoothstep(.38,.90,spot)):key_color.rgb;
	vec3 light_mix=mix(fill_color.rgb*0.55,local_key,0.48*bright+.46*spot);
	vec3 lit=base*(0.56+.54*lambert)+light_mix*(0.041+0.72*spot);
	lit+=mix(rim_color.rgb,key_color.rgb,spot)*luminous_vein*(0.32+bright*.36);
	lit+=key_color.rgb*(0.085*spot*bevel);
	// Bed surfaces reflect the particular weather in the air. These bands are
	// anchored to world XZ, not to the screen. No depth read or animated 3D redraw.
	float top=smoothstep(0.46,0.96,n.y);
	float edge_gloss=pow(1.0-clamp(abs(n.z),0.0,1.0),2.0);
	float polish=0.0;
	if(chapter==0 || chapter==3){
		// Porcelain sheen vs a pale granular frost coating.
		float sweep=sin(p.x*.034+p.y*.081+sin(p.y*.075)*1.9);
		polish=top*(.25+.75*smoothstep(.52,.97,sweep))*(.22+.78*key);
		lit+=vec3(.32,.46,.58)*polish*(chapter==3?.32:.22);
		if(chapter==3)lit=mix(lit,vec3(.66,.74,.79),top*(.11+.11*ink));
	}else if(chapter==4 || chapter==7){
		// Narrow broken glints on wet tops, never drawn across a dry front face.
		float ripple=.5+.5*sin(p.y*.52+sin(p.x*.095)*2.20+p.x*.09);
		polish=top*smoothstep(.76,.99,ripple)*(.28+.72*key);
		lit+=vec3(.24,.48,.53)*polish*.39;
	}else if(chapter==2){
		lit+=vec3(.96,.34,.08)*top*spot*(.07+.11*bevel);
	}else if(chapter==9 || chapter==10){
		lit+=mix(vec3(.29,.37,.72),vec3(.66,.48,.83),ink)*luminous_vein*(.48+.52*key);
	}
	// Air perspective retains silhouette blacks in the foreground without painting
	// the back wall the same value. Use a quiet band of local colour, no white veil.
	lit=mix(lit,deep_color.rgb+fill_color.rgb*.21,distance_veil*.12*(1.-spot));
	lit*=.95+top*.045+edge_gloss*.025;
	// Light stays at the architecture, not mixed into the full frame.
	lit=mix(lit,deep_color.rgb+base*0.28,distance_veil*.24*(1.0-spot*.66));
	lit=lit/(vec3(1.0)+0.31*max(vec3(0.0),lit-0.48));
	ALBEDO=clamp(lit,vec3(0.008),vec3(0.83));
}
