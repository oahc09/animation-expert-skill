#version 300 es
precision highp float;
uniform sampler2D atlas;
in vec2 texCoord;in vec4 tint;in vec4 shade;out vec4 fragment;
void main(){
  vec4 t=texture(atlas,texCoord);
  vec3 rgb=t.rgb*tint.rgb+(vec3(1.)-t.rgb)*shade.rgb;
  fragment=vec4(rgb*t.a*tint.a,t.a*tint.a);
}
