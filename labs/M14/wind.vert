#version 300 es
precision highp float;
layout(location=0) in vec3 position;
layout(location=1) in float flexibility;
layout(std140) uniform Environment {
    mat4 projection;
    vec4 motion; // materialSeconds, wind, spatial frequency, maximum displacement
};
void main() {
    float phase=motion.x*4.0+position.y*motion.z;
    float sway=motion.y*motion.w*clamp(flexibility,0.0,1.0);
    vec3 offset=vec3(sway*(0.75+0.25*sin(phase)),0.0,0.0);
    gl_Position=projection*vec4(position+offset,1.0);
}
