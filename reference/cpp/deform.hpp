#pragma once
#include "rig.hpp"
#include <array>

namespace anim {
struct Knot {V2 point,in,out;}; // absolute cubic control points
struct PathMorph {
    std::vector<Knot> knots;
    bool closed;
    std::string startId;
    PathMorph blend(const PathMorph& target,double weight) const;
};
struct MeshMorph {
    static std::vector<V3> blend(const std::vector<V3>& base,
        const std::vector<std::vector<V3>>& targets,const std::vector<double>& weights,bool relative);
};
struct FFD2D {
    std::array<V2,4> offsets; // 00,10,01,11
    V2 deform(V2 point,V2 uv) const;
};
}
