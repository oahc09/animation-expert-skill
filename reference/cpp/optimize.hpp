#pragma once
#include "gltf.hpp"
#include "segmented_rotation.hpp"
#include <array>
#include <utility>

namespace anim {
enum class PalettePath { Uniform, Texture, CPU };
struct Capabilities {
    int uniformVectors, textureSize, vertexTextures;
    PalettePath choose(std::size_t bones) const;
};
struct BakeClip {
    Time duration;
    std::vector<Pose> poses;
    BakeClip(const Rig& rig,const Clip& clip,Time duration,unsigned frames);
    Pose sample(Time local) const;
};
struct PlaybackResult {
    Pose pose;
    Hits hits;
    Time phase;
    bool baked;
};
class LodPlayer {
    Timeline time;
    EventCursor events;
    PoseSampler sampler;
public:
    explicit LodPlayer(Timeline timeline):time(std::move(timeline)){}
    PlaybackResult advance(Time logical,const Rig& rig,const Clip& original,const BakeClip& bake,
                           bool useBake,bool dynamicIK,Time interval=1);
};
struct Error {
    double local=0,world=0,degrees=0;
    bool fits(double position,double rotation) const;
};
struct Quantized {
    Time start,span;
    V4 low,high;
    std::vector<std::uint16_t> ticks;
    std::vector<std::array<std::uint16_t,4>> values;
    // Rotation records are actual little-endian bytes: dropped index + three uint16.
    // Smallest-three is distinct from track min/max quantization of T/S.
    std::vector<std::uint8_t> rotations;
    Track decode(std::size_t node,Property property) const;
    std::size_t bytes() const;
};
struct Optimized {
    Clip clip;
    std::vector<std::optional<Quantized>> packed;
    Error error;
    std::size_t bytes=0;
    std::vector<std::optional<SegmentedRotations>> segmented;
};
struct ClipOptimizer {
    double position=.001,rotation=.1;
    bool smallestThree=false; // Existing v1.0.0 authored/golden playback retains its codec.
    bool adaptiveRotation=false; // Opt-in: independently adjust each 16-key block against the full-rig budget.
    Optimized compress(const Rig& rig,const Clip& original) const;
};
}
