#pragma once
#include "time.hpp"
#include <glm/glm.hpp>
#include <glm/gtc/quaternion.hpp>
#include <map>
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
struct Attachment2D {
    std::string id, name, owner, topology; // ID, not displayed name, is identity.
    std::size_t pointCount=0;
    bool ready=true;
};
struct Slot {
    std::string id, attachment;
    std::size_t bone;
    bool visible=true;
    std::vector<V2> deform;
    int sequence=-1;
    bool manual=false;
};
struct SlotFrame {
    std::map<std::string,std::string> attachments;
    std::map<std::string,bool> visibility;
    std::optional<Order> drawOrder;
};
// A resolved attachment per slot: not a general DragonBones display-list importer.
using ResolvedSkin=std::map<std::string,std::string>;
enum class SkinMatch { Layered, OldIdentity, DefaultFallback };
struct SlotKey { std::int64_t time; SlotFrame frame; };
struct SlotResolver {
    std::vector<Slot> slots;
    std::vector<Slot> setup;
    std::map<std::string,Attachment2D> registry;
    Order drawOrder;
    std::uint64_t appearanceRevision=0;
    void rememberSetup();
    // Layers are applied in increasing priority; an explicitly empty attachment hides a slot.
    // OldIdentity matches asset ID, not display name. DefaultFallback may clear omitted slots.
    void composeSkin(SkinMatch profile,const ResolvedSkin& previous,const ResolvedSkin& base,
                     const std::vector<ResolvedSkin>& layers,const std::vector<std::string>& excluded={},
                     bool clearOmitted=false);
    void apply(const SlotFrame& frame,bool respectLocks=false);
    void setDeform(const std::string& slot,const std::string& owner,const std::string& topology,
                   const std::vector<V2>& offsets);
    void sample(const std::vector<SlotKey>& keys,std::int64_t time); // Absolute discrete seek.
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
