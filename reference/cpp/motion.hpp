#pragma once
#include "rig.hpp"
#include <functional>
#include <set>

namespace anim {
struct Layer {
    Pose pose;
    double weight;
    std::vector<double> mask;
    Pose reference; // empty = absolute
};
struct MixResult {
    Pose pose;
    std::vector<std::vector<double>> weights; // per bone, last column = rest
};
struct PoseMixer {
    static MixResult mix(const Pose& rest,const std::vector<Layer>& layers,double threshold=1e-5);
};
struct Edge {
    std::string from,to,trigger;
    int priority=0;
    Time fade=0;
    bool interruptible=true;
    Time open=0,close=INT64_MAX;
};
struct Transition {
    Time at;
    std::string from,to,reason;
    int priority;
};
class GraphRunner {
public:
    using Sample=std::function<Pose(const std::string&,Time)>;
    GraphRunner(std::set<std::string> states,std::vector<Edge> rules,std::string initial,Sample sample);
    Pose update(Time now,std::uint64_t sequence=0,std::set<std::string> triggers={});
    const std::string& state() const {return current;}
    std::vector<Transition> trace;
private:
    std::vector<Edge> edges;
    std::string current;
    Sample sample;
    Pose source;
    Time last=0,entered=0,fade=0;
    std::uint64_t consumed=0;
    bool interruptible=true;
    Pose evaluate(Time now) const;
};
struct RootDelta {
    V3 t{0};
    Quat r{1,0,0,0};
    RootDelta operator*(const RootDelta& b) const;
    RootDelta inverse() const;
    static RootDelta between(Time a,Time b,Time duration,const std::function<RootDelta(Time)>& local);
    static void strip(TRS& root,const TRS& rest);
};
class RetargetMap {
    struct Joint {std::size_t src,dst; Quat basis;};
    std::vector<Joint> joints;
    Pose original,base;
    std::size_t hipSrc,hipDst;
    double ratio;
public:
    RetargetMap(const Rig& src,const Rig& dst,const std::string& hip,
                const std::string& knee,const std::string& ankle);
    Pose apply(const Pose& pose) const;
    RootDelta scale(RootDelta delta) const {delta.t*=ratio;return delta;}
};
}
