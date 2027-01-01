#pragma once
#include "rig.hpp"

namespace anim {
enum class Property { Translation, Rotation, Scale };
enum class Interpolation { Step, Linear, Cubic };
struct Track {
    std::size_t node;
    Property property;
    Interpolation interpolation;
    std::vector<Time> times;
    std::vector<V4> values, in, out;
};
struct Clip {
    std::string name;
    std::vector<Track> tracks;
    std::uint64_t version=1;
};
struct SkinnedMesh {
    std::size_t node, skin;
    std::vector<V3> positions;
    std::vector<std::vector<Influence>> weights;
    Order indices;
};
struct Asset {
    Rig rig;
    std::vector<Clip> clips;
    std::vector<Skin> skins;
    std::vector<SkinnedMesh> meshes;
};
struct GltfAdapter {
    static Asset read(const std::string& bytes);
};
class PoseSampler {
    const Clip* owner=nullptr;
    std::uint64_t version=0;
    Order cursors;
public:
    Pose sample(const Rig& rig,const Clip& clip,Time t,bool cached=true);
};
}
