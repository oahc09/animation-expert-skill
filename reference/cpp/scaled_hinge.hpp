#pragma once
#include "rig.hpp"
namespace anim {
// root-local rest offsets (a,0),(b,0). The first segment has a signed x/y scale;
// the second segment's effective length b already includes its own x scale.
struct HingePose2D {
    V2 joint,tip; double shoulder,elbow,worldResidual,minRadius,maxRadius;
    bool reachable; unsigned branchCount;
};
HingePose2D solveScaledHinge2D(const Mat& parent,V2 localRoot,double a,double b,
    V2 upperScale,V2 worldTarget,int worldBend,double previousElbow=0,double previousShoulder=0);
}
