#pragma once
#include "rig.hpp"
#include <array>
#include <random>

namespace anim {
struct Spring1D {
    double x=0,v=0,omega=10,zeta=1;
    void advance(double target,double seconds);
};
class EarChain {
public:
    using Points=std::array<V2,6>;
    explicit EarChain(double segment=.1,double compliance=0);
    void step(V2 acceleration,double h=1./120,int iterations=16);
    Points display(double alpha) const;
    const Points& points() const {return current;}
    double stretch() const;
private:
    Points current,previous,velocity;
    double rest,compliance;
};
struct InputSample {
    Time at;
    V2 direction;
    double strength,confidence;
    bool drag=false;
};
struct Behavior {
    double head=0,breath=0,wind=0,materialSeconds=0;
    bool blink=false;
    EarChain::Points ear{};
    std::vector<V2> particles;
};
class InputReplay {
public:
    InputReplay(std::vector<InputSample> recording,std::uint32_t seed,bool sensor=true);
    Behavior advance(Time now,bool secondary=true);
    std::vector<std::string> events;
    Time dropped=0;
    bool profileConstraints=false;
    std::int64_t constraintNs=0;
private:
    std::vector<InputSample> inputs;
    std::size_t cursor=0;
    std::mt19937 random;
    std::vector<V2> seeds;
    bool sensor,active=false,stale=true;
    Time last=0,ticks=0,lastSample=0;
    double target=0,filtered=0;
    EarChain chain;
    Spring1D follow;
    void step(Time at,bool physics);
};
}
