#version 300 es
precision highp float;
precision highp int;
// Define SKIN_WIDTH=2/4/8 and JOINT_LOCAL=0/1 when linking the program.
// Weights arrive normalized from the actual unsigned-byte vertex buffer.
layout(location=0) in vec3 bindPoint;
layout(location=1) in uvec4 jointsLo;
layout(location=2) in uvec4 jointsHi;
layout(location=3) in vec4 weightsLo;
layout(location=4) in vec4 weightsHi;
#if JOINT_LOCAL
layout(location=5) in vec3 local0;
layout(location=6) in vec3 local1;
#if SKIN_WIDTH > 2
layout(location=7) in vec3 local2;
#endif
#if SKIN_WIDTH > 3
layout(location=8) in vec3 local3;
#endif
#if SKIN_WIDTH > 4
layout(location=9) in vec3 local4;
#endif
#if SKIN_WIDTH > 5
layout(location=10) in vec3 local5;
#endif
#if SKIN_WIDTH > 6
layout(location=11) in vec3 local6;
#endif
#if SKIN_WIDTH > 7
layout(location=12) in vec3 local7;
#endif
#endif
uniform mat4 palette[32];
out vec3 outPosition;
void main() {
#if JOINT_LOCAL
vec3 locals[SKIN_WIDTH];
locals[0]=local0;
locals[1]=local1;
#if SKIN_WIDTH > 2
locals[2]=local2;
#endif
#if SKIN_WIDTH > 3
locals[3]=local3;
#endif
#if SKIN_WIDTH > 4
locals[4]=local4;
#endif
#if SKIN_WIDTH > 5
locals[5]=local5;
#endif
#if SKIN_WIDTH > 6
locals[6]=local6;
#endif
#if SKIN_WIDTH > 7
locals[7]=local7;
#endif
#endif
    vec3 p = vec3(0.0);
    for (int i = 0; i < SKIN_WIDTH; ++i) {
        uint joint = i < 4 ? jointsLo[i] : jointsHi[i - 4];
        float w = i < 4 ? weightsLo[i] : weightsHi[i - 4];
#if JOINT_LOCAL
        vec3 q = locals[i];
#else
        vec3 q = bindPoint;
#endif
        p += w * (palette[joint] * vec4(q, 1.0)).xyz;
    }
    outPosition = p;
    gl_Position = vec4(p, 1.0);
}
