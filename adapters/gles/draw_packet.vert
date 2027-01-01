#version 300 es
precision highp float;
layout(location=0) in vec2 pixel;
layout(location=1) in vec2 uv;
layout(location=2) in vec4 light;
layout(location=3) in vec4 dark;
out vec2 texCoord;out vec4 tint;out vec4 shade;
void main(){gl_Position=vec4(pixel/16.0-1.0,0.0,1.0);texCoord=uv;tint=light;shade=dark;}
