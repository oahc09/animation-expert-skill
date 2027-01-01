#pragma once
#include "dynamics.hpp"
#include "motion.hpp"
#include <cmath>
#include <set>

namespace lamb_scene {
using namespace anim;
constexpr double tau=6.283185307179586;
inline Quat zrot(double a){return glm::angleAxis(a,V3(0,0,1));}
inline std::vector<InputSample> input(bool continuous) {
    std::vector<InputSample> list;
    for(Time t=continuous?0:3000000;t<=(continuous?6600000:3800000);t+=100000) {
        double v=continuous?std::sin(t/650000.):.88;
        list.push_back({t,{v,0},std::abs(v),1,true});
    }
    return list;
}
struct Lamb {
    Rig2D rig;
    InputReplay replay;
    GraphRunner graph;
    std::size_t cursor=0;
    explicit Lamb(const std::string& data,unsigned seed,bool continuous)
        :rig(Rig2D::parse(data)),replay(input(continuous),seed,false),
         graph({"idle","tap"},{{"idle","tap","touch",1,100000},{"tap","idle","settle",1,100000}},
            "idle",[](const std::string& state,Time t) {
                Pose p(1);
                if(state=="tap") {
                    double u=std::min(1.,t/1000000.);
                    p[0].t.y=.28*std::sin(u*tau*.5);
                    p[0].r=zrot(-.18*std::sin(u*tau));
                }
                return p;
            }) {}
    std::vector<std::string> events;
    Behavior sample(Time t) {
        events.clear();
        auto b=replay.advance(t);
        while(cursor<replay.events.size()) events.push_back(replay.events[cursor++]);
        std::set<std::string> triggers;
        if(t>=4000000 && rig.layers.slots.at(2).attachment=="coral") {
            rig.layers.change("scarf","mint");
            events.push_back("outfit");
        }
        if(t>=5000000 && graph.trace.empty()) triggers.insert("touch");
        if(t>=6000000 && graph.state()=="tap") triggers.insert("settle");
        for(auto& name:triggers) events.push_back(name);
        auto action=graph.update(t,t+1,triggers);
        Pose pose=rig.bones.rest;
        pose[0]=action[0];
        pose[1].t.y+=b.breath;
        pose[1].r=zrot(-b.head*.48);
        pose[2].r=zrot(.12+b.ear.back().x*1.2);
        pose[3].r=zrot(-.12+b.ear.back().x*1.2);
        pose[8].r=zrot(.07*b.wind);
        rig.update(pose);
        return b;
    }
};
}
