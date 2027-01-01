#version 300 es
precision highp float;
uniform sampler2D page;uniform bool inputPMA;uniform float inheritedOpacity;
in vec2 tc;in vec4 l;in vec4 d;out vec4 outColor;
void main(){
 vec4 t=texture(page,tc);vec3 sourcePMA=inputPMA?t.rgb:t.a*t.rgb;
 // Tint in straight space, but evaluate directly in premultiplied space; no divide by tiny alpha.
 vec3 rgb=sourcePMA*l.rgb+(vec3(t.a)-sourcePMA)*d.rgb;
 outColor=vec4(rgb,t.a)*l.a*inheritedOpacity;
}
