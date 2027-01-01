#version 300 es
precision highp float;precision highp int;
in vec3 world,rgb;in vec2 motion;flat in vec2 origin;
uniform int ground,passID,grid,shadows;uniform highp sampler2D lightDepth;
out vec4 rgba;
void main(){
 if(passID==1||passID==2){rgba=vec4(vec3(gl_FragCoord.z),1.);return;}
 if(passID==3){rgba=vec4(motion,0.,1.);return;}
 if(ground==1){
  vec2 l=.17*(world.xz-world.y*vec2(.50,.25));vec2 uv=.5+.5*(origin+l/float(grid));
  float hit=texture(lightDepth,uv).r;float z=.5-.07*world.y;
  bool dark=shadows==1 && z-.009>hit;
  rgba=vec4(dark?vec3(.16,.23,.27):vec3(.42,.56,.60),.5);return;
 }
 vec3 n=cross(dFdx(world),dFdy(world));n=n/max(length(n),1e-8);
 float diffuse=.40+.60*max(dot(n,normalize(vec3(.50,1.,.25))),0.);
 rgba=vec4(pow(clamp(rgb*diffuse,0.,1.),vec3(1./2.2)),1.);
}
