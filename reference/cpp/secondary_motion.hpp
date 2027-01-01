#pragma once
#include "dynamics.hpp"
#include <functional>
namespace anim {
// Three owned models: do not translate source-runtime stiffness to compliance.
enum class SecondaryModel { TargetSpring, VerletLengths, XPBD };
struct ChainEnvironment {
    V2 acceleration{0,-9.81}, root{0,0};
    V2 normal{1,0}; double offset=-.12; // unilateral dot(normal,p) >= offset
};
struct ChainMetrics { double kinetic=0, stretch=0, penetration=0; };
class SecondaryMotion {
public:
    using Points=EarChain::Points;
    using Driver=std::function<ChainEnvironment(std::uint64_t)>;
    explicit SecondaryMotion(SecondaryModel model, double compliance=0);
    void reset(V2 root={0,0});
    void teleport(V2 displacement);
    // In saturating frames carry all unconsumed debt. A zero delta never advances.
    unsigned advance(Time elapsed, const Driver&, unsigned budget=32);
    Points poseOnly() const;
    ChainMetrics metrics(const ChainEnvironment&) const;
    const Points& points() const {return pos;}
    std::uint64_t tick() const {return steps;}
    std::uint64_t pendingUnits() const {return credit;} // 1 step = 1,000,000
private:
    SecondaryModel model;
    double compliance;
    Points pos{},prev{},vel{};
    std::uint64_t steps=0, credit=0;
    void step(const ChainEnvironment&);
};
}
