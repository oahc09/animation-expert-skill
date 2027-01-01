#pragma once
#include "rig.hpp"
#include <string>
namespace anim {
// Canonical Y-up plane. The columns are stored explicitly; flattening to TRS loses shear.
struct Affine2 {
    V2 x{1,0},y{0,1},t{0,0};
    V2 vector(V2 v)const{return x*v.x+y*v.y;}
    V2 point(V2 v)const{return vector(v)+t;}
    double det()const{return x.x*y.y-x.y*y.x;}
    Affine2 thenLocal(const Affine2& local)const{return {vector(local.x),vector(local.y),point(local.t)};}
    static Affine2 axes(V2 t,double rotation,double shearX,double shearY,V2 scales); // radians
    std::optional<Affine2> inverse(double relativeEpsilon=1e-10)const;
};
enum class PlaneInheritance { Full, ParentPosition, OrthoWithMirror, OrthoNoMirror };
Affine2 inherit2(const Affine2& parent,const Affine2& local,PlaneInheritance mode);
struct TransformWeights {double move=1,angle=1,scale=1,shear=1;};
struct Constraint2 {
    bool inWorld=true,relative=false;
    TransformWeights weight;
    V2 localOffset{0,0};
    double rotationOffset=0;
    int extraTurns=0;
};
struct Applied2 { Affine2 local,world; bool valid=true;std::string diagnostic; };
// Relative modes apply a change measured from targetRest, never cumulative feedback on last frame.
// Inputs base/target/targetRest are freshly evaluated locals in their corresponding parents.
Applied2 apply2(const Constraint2& constraint,const std::string& bone,const Affine2& base,
                const Affine2& parent,const Affine2& target,const Affine2& targetRest,
                const Affine2& targetParent,const Applied2& lastValid);
}
