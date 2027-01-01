#version 300 es
precision highp float; precision highp int;
layout(location=0) in vec3 point;
layout(location=1) in vec3 baseColor;
layout(location=2) in vec4 bone;
layout(location=3) in vec4 weight;
layout(location=4) in vec3 morphA;
layout(location=5) in vec3 morphB;
layout(location=6) in vec3 morphC;
uniform highp sampler2D poses; uniform ivec2 framePair[64];
uniform int baked,grid,passID,ground,frozen;
out vec3 world,rgb;out vec2 motion;flat out vec2 origin;
vec4 fetchPose(int i,int y){return texelFetch(poses,ivec2(i,y),0);}
vec3 deform(int y){
 if(baked==1)return fetchPose(gl_VertexID,y).xyz;
 vec3 w=fetchPose(textureSize(poses,0).x-1,y).xyz;
 vec4 p=vec4(point+morphA*w.x+morphB*w.y+morphC*w.z,1.0);vec3 a=vec3(0);
 for(int k=0;k<4;++k){if(weight[k]==0.0)continue;int j=int(bone[k])*4;
 mat4 m=mat4(fetchPose(j,y),fetchPose(j+1,y),fetchPose(j+2,y),fetchPose(j+3,y));a+=(m*p).xyz*weight[k];}return a;
}
vec3 viewP(vec3 p){return vec3(.18*(.90*p.x-.43*p.z),.25*(-.15*p.x+.93*p.y-.31*p.z-1.75),-.09*dot(p,vec3(.4,.36,.84)));}
vec3 lightP(vec3 p){return vec3(.17*(p.x-.5*p.y),.17*(p.z-.25*p.y),-.14*p.y);}
void main(){
 int id=gl_InstanceID; origin=vec2(-1.)+(vec2(id%grid,id/grid)*2.+1.)/float(grid);
 ivec2 pair=framePair[id];world=ground==1?point:deform(pair.y);rgb=baseColor;
 vec3 vp=viewP(world);vec3 old=ground==1||frozen==1?world:deform(pair.x);
 motion=(vp.xy-viewP(old).xy)/float(grid);
 vec3 p=passID==2?lightP(world):vp;
 gl_Position=vec4(origin+p.xy/float(grid),p.z,1.);
}
