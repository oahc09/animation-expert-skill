#pragma once
#include "rig.hpp"
#include <array>
namespace anim {
struct DrawVertex { V2 xy,uv; V4 light,dark; };
using DrawTri=std::array<DrawVertex,3>;
// A simple (not self-intersecting) mask may be concave. Holes require separate scopes.
struct ClipScope {
    std::vector<std::array<V2,3>> pieces;
    std::string endSlot;
    std::uint64_t generation=0;
    bool begin(const std::vector<V2>& contour,std::string last); // nested start is ignored
    void finish(const std::string& visitedSlot); // called even if hidden
    std::vector<DrawTri> clip(const DrawTri& triangle) const;
};
struct DrawKey {
    std::string texture,material,blend,vertexLayout;
    bool premultiplied=false;
    std::uint64_t clipGeneration=0;
};
struct Packet { DrawKey key; std::vector<DrawTri> triangles; std::vector<std::string> slots; };
struct PacketStream {
    ClipScope scope;
    std::vector<Packet> packets;
    std::vector<std::string> reasons;
    void append(std::string slot,bool visible,DrawKey key,const std::vector<DrawTri>& triangles);
};
}
