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
enum class DeformSpace { AbsoluteBind, InfluenceLocalDelta, WorldCorrection };
struct SparseSpan2D {std::size_t first;std::vector<V2> values;};
struct DeformBuffer {
    DeformSpace space;
    std::string owner,topology;
    std::vector<V2> values;
    static DeformBuffer unpack(DeformSpace space,std::string owner,std::string topology,
        const std::vector<V2>& bindOrZeros,const std::vector<SparseSpan2D>& spans);
    void requireOwner(const std::string& ownerId,const std::string& topologyId) const;
    std::vector<V2> evaluate(const Slot& slot,const Attachment2D& attachment,const std::vector<Mat>& world,
        const std::vector<V2>& bind,const std::vector<std::vector<LocalInfluence>>& weights) const;
};
// Grid keys are parameter-space coordinates; values are displacements. Missing corners
// fall back to a specified nearest authored key, not silently fabricated zero.
struct GridPoint {V2 key,delta;};
enum class GridBounds { Clamp, Extrapolate };
struct ParameterGrid {
    std::vector<double> x,y;
    std::map<std::pair<double,double>,V2> keys;
    static ParameterGrid build(const std::vector<GridPoint>& points);
    V2 sample(V2 param,GridBounds bounds=GridBounds::Clamp,bool* missing=nullptr) const;
};
V2 transformDelta(const Mat& m,V2 delta);
}
