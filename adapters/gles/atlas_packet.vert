#version 300 es
precision highp float;
layout(location=0) in vec2 xy;layout(location=1) in vec2 uv;
layout(location=2) in vec4 light;layout(location=3) in vec4 dark;
uniform vec2 extent;out vec2 tc;out vec4 l;out vec4 d;
void main(){gl_Position=vec4(2.*xy/extent-1.,0,1);tc=uv;l=light;d=dark;}
