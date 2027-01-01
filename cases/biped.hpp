#pragma once
#include "lamb.hpp"
#include "optimize.hpp"
#include <algorithm>

namespace biped_scene {
using namespace anim;
using lamb_scene::tau;
using lamb_scene::zrot;
inline Quat xrot(double a){return glm::angleAxis(a,V3(1,0,0));}

inline Rig biped(double scale) {
    Rig r;
    auto bone=[&](std::string id,int parent,V3 t) {
        r.ids.push_back(id);r.parent.push_back(parent);r.rest.push_back({t});
    };
    bone("pelvis",-1,{0,.87*scale,0});
    bone("torso",0,{0,.28,0});
    bone("head",1,{0,.33,0});
    for(int side:{-1,1}) {
        std::string s=side<0?"L":"R";
        int base=int(r.ids.size());
        bone(s+"Hip",0,{side*.15,0,0});
        bone(s+"Knee",base,{0,-.5*scale,0});
        bone(s+"Foot",base+1,{0,-.5*scale,0});
        bone(s+"Shoulder",1,{side*.3,.12,0});
        bone(s+"Elbow",base+3,{0,-.28,0});
        bone(s+"Hand",base+4,{0,-.26,0});
    }
    r.prepare();
    return r;
}
inline Clip stride() {
    Clip c{"stride"};
    for(int node:{3,4,6,9,10,12}) {
        Track tr{std::size_t(node),Property::Rotation,Interpolation::Linear};
        for(int i=0;i<=32;++i) {
            auto phase=tau*i/32+(node>=9?tau/2:0.);
            double angle=node%6==3?-.22-.42*std::cos(phase):
                         node%6==4?.38+.68*std::max(0.,std::sin(phase)):.44*std::cos(phase);
            auto q=xrot(angle);
            tr.times.push_back(i*31250);
            tr.values.emplace_back(q.x,q.y,q.z,q.w);
        }
        c.tracks.push_back(tr);
    }
    return c;
}
struct Runner {
    Rig src=biped(1),longLeg=biped(1.2);
    RetargetMap map{src,longLeg,"pelvis","LKnee","LFoot"};
    Clip raw=stride(),compact=ClipOptimizer{}.compress(src,raw).clip;
    BakeClip bake{src,compact,1000000,32};
    LodPlayer player{Timeline(1000000,{250000,750000})};
    TwoBoneIK ik[2][2];
    std::array<std::vector<Pose>,2> legBake;
    bool noIK=false,noRoot=false,noCompression=false;
    struct Sample {
        std::vector<std::string> events;
        std::array<RootDelta,2> roots;
        std::array<std::vector<Mat>,2> worlds;
        bool running=false,baked=false;
        Time phase=0;
        double slip=0;
    };
    void restart() {
        player=LodPlayer(Timeline(1000000,{250000,750000}));
        for(auto& pair:ik) for(auto& leg:pair) leg=TwoBoneIK{};
        for(auto& saved:legBake) saved.clear();
    }
    Sample sample(Time t) {
        Sample sample;
        bool running=t>=2000000;
        Time clock=running?2000000+(t-2000000)*2:t;
        bool baked=t>=1000000 && t<2000000;
        bool lock=!noIK && !baked;
        auto result=player.advance(clock,src,noCompression?raw:compact,bake,baked,lock);
        for(auto marker:result.hits.times) sample.events.push_back("step:"+std::to_string(marker));
        if(t==1000000) sample.events.push_back("bake");
        if(t==2000000) sample.events.push_back("run");
        sample.running=running;
        sample.baked=result.baked;
        sample.phase=result.phase;
        auto pose=result.pose;
        auto wave=src.rest;
        wave[12].r=zrot(1.32);
        wave[13].r=zrot(1.36+.4*std::sin(t*tau/450000.));
        std::vector<double> mask(src.rest.size());
        mask[12]=mask[13]=1;
        double amount=std::clamp(std::min((t-400000)/300000.,(3500000-t)/300000.),0.,1.);
        pose=PoseMixer::mix(src.rest,{{pose,1},{wave,amount,mask,src.rest}}).pose;
        auto path=[](Time local) {
            double u=local/1e6;
            return RootDelta{{0,0,.64*u},glm::angleAxis(.30*u,V3(0,1,0))};
        };
        auto rootAt=[&](Time at) {
            return noRoot?RootDelta{}:RootDelta::between(0,at,1000000,path);
        };
        double worst=0;
        for(int variant=0;variant<2;++variant) {
            auto& rig=variant?longLeg:src;
            auto p=variant?map.apply(pose):pose;
            auto root=rootAt(clock);
            if(variant) root=map.scale(root);
            p[0].t.y+=(running?.055:.025)*(1-std::cos(tau*2*clock/1e6));
            // The first walk loop supplies the post-IK local legs for each
            // proportion. Preserve the independent upper-body layer on playback.
            if(baked && !noIK) {
                auto& saved=legBake[variant].at(std::size_t(result.phase*30/1000000));
                for(int j:{3,4,5,9,10,11}) p[j]=saved[j];
            }
            V3 pins[2];
            bool planted[2]{};
            for(int side=0;side<2;++side) {
                auto phase=Timeline(1000000).map(clock+side*500000).local;
                auto start=clock-phase;
                auto base=rootAt(start+250000);
                if(variant) base=map.scale(base);
                pins[side]=base.t+base.r*V3(side?.15:-.15,0,0);
                planted[side]=phase<=500000;
                if(lock) {
                    V3 target=pins[side];
                    if(!planted[side]) {
                        double u=(phase-500000)/500000.;
                        auto next=rootAt(start+1250000);
                        if(variant) next=map.scale(next);
                        target=glm::mix(target,next.t+next.r*V3(side?.15:-.15,0,0),u*u*(3-2*u));
                        target.y=(running?.24:.13)*std::sin(u*tau/2);
                    }
                    auto local=glm::inverse(root.r)*(target-root.t);
                    ik[variant][side].apply(rig,p,5+side*6,local,{0,0,1});
                }
            }
            if(t<1000000) legBake[variant].push_back(p);
            auto world=rig.fk(p);
            for(int side=0;side<2;++side) if(planted[side])
                worst=std::max(worst,glm::distance(root.t+root.r*V3(world[5+side*6][3]),pins[side]));
            sample.roots[variant]=root;
            sample.worlds[variant]=std::move(world);
        }
        sample.slip=worst;
        return sample;
    }
};
}
