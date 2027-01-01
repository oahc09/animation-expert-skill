#pragma once
#include "time.hpp"
#include <glm/glm.hpp>
#include <glm/gtc/quaternion.hpp>
#include <optional>
#include <string>

namespace anim {
using V2=glm::dvec2;
using V3=glm::dvec3;
using V4=glm::dvec4;
using Mat=glm::dmat4;
using Quat=glm::dquat;
struct TRS {
    V3 t{0};
    Quat r{1,0,0,0};
    V3 s{1};
    Mat matrix() const;
};
using Pose=std::vector<TRS>;
using Order=std::vector<std::size_t>;
using Dependencies=std::vector<std::vector<std::size_t>>;
Order sortDependencies(const std::vector<std::string>& ids,const Dependencies& deps);
struct Rig {
    std::vector<std::string> ids;
    std::vector<int> parent;
    Pose rest;
    Order order;
    void prepare();
    std::vector<Mat> fk(const Pose& pose) const;
};
struct Slot {
    std::string id, attachment;
    std::size_t bone;
    bool visible=true;
};
struct SlotResolver {
    std::vector<Slot> slots;
    void change(const std::string& id,const std::string& attachment);
    std::vector<Slot> draw() const;
};
struct Rig2D {
    Rig bones;
    SlotResolver layers;
    std::vector<Mat> world;
    std::vector<std::string> constraints;
    static Rig2D parse(const std::string& json);
    void update(const Pose& pose) { world=bones.fk(pose); }
};
struct LocalInfluence { std::size_t bone; V2 point,offset; double weight; };
struct Mesh2D {
    static V2 vertex(const std::vector<Mat>& world,std::size_t slot,V2 bind,
                     std::optional<V2> replacement,const std::vector<LocalInfluence>& weights);
};
struct Skin {
    Order joints;
    std::vector<Mat> inverseBind;
};
struct Influence { std::size_t joint; double weight; };
struct SkinResult {
    V3 full, selected;
    double truncationError;
    bool cpuFallback;
};
struct SkinCPU {
    static std::vector<Mat> palette(const Skin& skin,const std::vector<Mat>& world,Mat mesh);
    static SkinResult vertex(V3 point,const std::vector<Mat>& palette,
                             std::vector<Influence> weights,double budget);
    static V3 normal(Mat m,V3 n);
};
struct Solution {
    V3 joint, end;
    double angle, residual;
    bool degenerate;
};
struct TwoBoneIK {
    V3 lastBend{0,1,0}, lastAxis{1,0,0}, lastPole{0};
    Solution solve(V3 root,V3 target,V3 poleDirection,double a,double b);
    // Direct, unscaled chain. Rotate local bones and rebuild descendant worlds.
    Solution apply(const Rig& rig,Pose& pose,std::size_t tip,V3 target,V3 poleDirection);
};
}
