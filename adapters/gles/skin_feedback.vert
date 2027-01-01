#version 300 es
precision highp float;
precision highp int;
// SKIN_WIDTH is inserted after the version: 2, 4, or 8 influences.
// Attributes are (palette index, byte weight, rest-in-joint x, rest-in-joint y).
layout(location=0) in vec4 i0;
layout(location=1) in vec4 i1;
#if SKIN_WIDTH >= 4
layout(location=2) in vec4 i2;
layout(location=3) in vec4 i3;
#endif
#if SKIN_WIDTH == 8
layout(location=4) in vec4 i4;
layout(location=5) in vec4 i5;
layout(location=6) in vec4 i6;
layout(location=7) in vec4 i7;
#endif
uniform vec3 rowX[32];
uniform vec3 rowY[32];
out vec2 skinPoint;
void main() {
    vec4 influence[SKIN_WIDTH];
    influence[0]=i0;
    influence[1]=i1;
#if SKIN_WIDTH >= 4
    influence[2]=i2;
    influence[3]=i3;
#endif
#if SKIN_WIDTH == 8
    influence[4]=i4;
    influence[5]=i5;
    influence[6]=i6;
    influence[7]=i7;
#endif
    skinPoint = vec2(0.0);
    for (int j=0; j<SKIN_WIDTH; ++j) {
        vec4 term=influence[j];
        int i=int(term.x);
        vec3 p=vec3(term.zw, 1.0);
        skinPoint += (term.y/255.0)*vec2(dot(rowX[i],p),dot(rowY[i],p));
    }
    gl_Position=vec4(skinPoint,0.0,1.0);
}
