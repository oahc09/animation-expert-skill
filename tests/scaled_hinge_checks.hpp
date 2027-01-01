#pragma once
#include "scaled_hinge.hpp"
inline void scaledHingeChecks() {
    using namespace anim;
    Mat p(1.);V2 root{0,0};
    auto s=solveScaledHinge2D(p,root,3,4,{1,1},{5,0},1);
    CHECK(s.reachable && s.worldResidual<1e-12 && std::abs(s.elbow-std::acos(0.))<1e-12);
    auto b=solveScaledHinge2D(p,root,3,4,{1,1},{5,0},-1);
    CHECK(b.joint.y>0 && s.joint.y<0);
    auto far=solveScaledHinge2D(p,root,3,4,{1,1},{9,0},1);
    CHECK(!far.reachable && std::abs(far.worldResidual-2)<1e-12);
    auto one=solveScaledHinge2D(p,root,3,4,{.5,2},{7.8,0},1,1,-1.3);
    auto two=solveScaledHinge2D(p,root,3,4,{.5,2},{7.8,0},1,2,-1.65);
    CHECK(one.branchCount==2 && two.branchCount==2 && std::abs(one.elbow-two.elbow)>.5 && one.worldResidual<1e-12 && two.worldResidual<1e-12);
    auto fold=solveScaledHinge2D(p,root,4,4,{.5,2},{0,0},1,.3,.74);
    CHECK(fold.reachable && fold.shoulder==.74 && fold.worldResidual<1e-12);
    p[0][0]=-1;
    auto reflected=solveScaledHinge2D(p,root,3,4,{.5,2},{-7.8,0},-1,1,-1.3);
    CHECK(std::abs(reflected.joint.x+one.joint.x)<1e-12 && std::abs(reflected.joint.y-one.joint.y)<1e-12);
    rejects([&]{solveScaledHinge2D(p,root,0,4,{1,1},{5,0},1);},"invalid");
}
