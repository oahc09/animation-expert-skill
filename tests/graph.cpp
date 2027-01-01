#include "rig_checks.hpp"
#include "motion.hpp"
#include "deform.hpp"
#include "dynamics.hpp"
#include <json.hpp>
#include <algorithm>
#include <cmath>
#include <map>

using namespace anim;
using Json=nlohmann::json;
namespace {
Json report;
void mixer() {
    Pose rest(3),a=rest,b=rest;
    b[0].t.x=10;
    b[1].r=-a[1].r;
    auto mixed=PoseMixer::mix(rest,{{a,1},{b,3}});
    CHECK(mixed.pose[0].t.x==7.5 && mixed.pose[1].r.w==1);
    CHECK(PoseMixer::mix(rest,{{b,0}}).pose[0].t.x==0);
    CHECK(PoseMixer::mix(rest,{{b,.25}},1).pose[0].t.x==2.5);
    Pose walk=rest,wave=rest;
    walk[0].t.x=.3;
    walk[1].r=glm::angleAxis(.25,V3(1,0,0));
    wave[0].t.x=99;
    wave[1].r=glm::angleAxis(.8,V3(0,0,1));
    for(double w:{0.,.5,1.}) {
        auto out=PoseMixer::mix(rest,{{walk,1},{wave,w,{0,1,0},rest}});
        CHECK(out.pose[0].t==walk[0].t && out.pose[2].r==rest[2].r);
        auto expected=walk[1].r*glm::angleAxis(.8*w,V3(0,0,1));
        CHECK(std::abs(glm::dot(out.pose[1].r,expected)-1)<1e-12);
        report["wave"].push_back({{"weights",out.weights},{"armRadians",.8*w}});
    }
    rejects([&]{PoseMixer::mix(rest,{{a,1,{1,0}}});},"size");
}

void graph() {
    std::map<std::string,double> centers{{"idle",0},{"walk",1},{"run",3},{"tap",5}};
    auto sample=[&](const std::string& id,Time) {
        Pose pose(1);
        pose[0].t.x=centers.at(id);
        return pose;
    };
    GraphRunner g({"idle","walk","run","tap"},{
        {"idle","walk","go",1,100000},
        {"walk","run","fast",2,200000,true,100000},
        {"run","idle","stop",2,100000},
        {"run","tap","click",3,120000,false},
        {"tap","idle","click",1,0},
        {"tap","walk","go",1,0}
    },"idle",sample);
    g.update(0,1,{"go"});
    g.update(40000,2,{"fast"});
    CHECK(g.state()=="walk");
    g.update(100000,3,{"fast"});
    auto before=g.update(150000);
    auto after=g.update(150000,4,{"click","stop"});
    CHECK(g.state()=="tap" && before[0].t.x==1.5 && after[0].t==before[0].t);
    CHECK(g.update(150000,4,{"click"})[0].t==after[0].t);
    g.update(160000,5,{"go"});
    CHECK(g.state()=="tap" && g.trace.size()==3);
    CHECK(g.update(270000,5,{"go"})[0].t.x==5 && g.state()=="tap");
    for(auto& t:g.trace)
        report["transitions"].push_back({{"atUs",std::to_string(t.at)},{"from",t.from},
            {"to",t.to},{"reason",t.reason},{"priority",t.priority}});
    GraphRunner cycle({"tap","idle","walk"},{{"tap","idle","go"},{"idle","walk",""},{"walk","idle",""}},"tap",sample);
    auto displayed=cycle.update(0);
    try {displayed=cycle.update(1,1,{"go"});CHECK(false);} catch(const std::runtime_error& e) {
        CHECK(std::string(e.what()).find("idle -> walk -> idle")!=std::string::npos);
        CHECK(displayed.at(0).t.x==5 && cycle.state()=="tap" && cycle.trace.empty());
        std::cout<<"held tap pose: "<<e.what()<<"\n";
    }
    CHECK(cycle.update(2).at(0).t==displayed[0].t);
    rejects([&]{GraphRunner bad({"idle"},{{"idle","missing",""}},"idle",sample);},"missing");
    std::cout<<"interrupt x="<<before[0].t.x<<" -> "<<after[0].t.x<<" transitions="<<g.trace.size()<<"\n";
}

Rig biped(double scale) {
    Rig r{{"hip","leftKnee","leftFoot","rightKnee","rightFoot","leftHip","rightHip"},
          {-1,5,1,6,3,0,0},Pose(7)};
    r.rest[0].t.y=.8*scale;
    r.rest[5].t.x=-.1*scale;
    r.rest[6].t.x=.1*scale;
    for(int i=1;i<=4;++i) r.rest[i].t={0,-.5*scale,0};
    r.prepare();
    return r;
}
void retarget() {
    auto src=biped(1),dst=biped(1.2);
    RetargetMap map(src,dst,"hip","leftKnee","leftFoot");
    rejects([&]{RetargetMap bad(src,dst,"pelvis","leftKnee","leftFoot");},"pelvis");
    auto straight=[](Time t){return RootDelta{{t/1e6,0,0}};};
    auto delta=RootDelta::between(900000,1200000,1000000,straight);
    CHECK(std::abs(delta.t.x-.3)<1e-12 && std::abs(map.scale(delta).t.x-.36)<1e-12);
    auto turn=[](Time t){return RootDelta{{t/1e6,0,0},glm::angleAxis(glm::radians(90.)*t/1e6,V3(0,0,1))};};
    auto two=RootDelta::between(0,2000000,1000000,turn);
    CHECK(glm::distance(two.t,V3(1,1,0))<1e-10);
    CHECK(glm::length((two*RootDelta::between(2000000,0,1000000,turn)).t)<1e-10);
    auto rotated=dst;
    rotated.rest[1].r=glm::angleAxis(glm::radians(90.),V3(0,1,0));
    auto input=src.rest;
    input[1].r=glm::angleAxis(.4,V3(1,0,0));
    RetargetMap alternate(src,rotated,"hip","leftKnee","leftFoot");
    CHECK(std::abs(glm::dot(alternate.apply(input)[1].r,input[1].r*rotated.rest[1].r)-1)<1e-12);
    TwoBoneIK left,right;
    double worst=0;
    for(int i=0;i<=60;++i) {
        auto pose=src.rest;
        pose[0].t.x=i*.005;
        auto result=map.apply(pose);
        auto advance=result[0].t-dst.rest[0].t;
        RootDelta::strip(result[0],dst.rest[0]);
        CHECK(glm::length(result[0].t-dst.rest[0].t)<1e-12);
        double slip=0;
        for(int foot:{2,4}) {
            V3 pin(foot==2?-.12:.12,0,0);
            auto& ik=foot==2?left:right;
            ik.apply(dst,result,foot,pin-advance,{0,0,1});
        }
        auto world=dst.fk(result);
        for(int foot:{2,4}) {
            V3 pin(foot==2?-.12:.12,0,0);
            slip=std::max(slip,glm::distance(advance+V3(world[foot][3]),pin));
        }
        report["contact"].push_back({{"advance",advance.x},{"slip",slip}});
        worst=std::max(worst,slip);
    }
    CHECK(worst<=.01);
    std::cout<<"root 0.3 -> "<<map.scale(delta).t.x<<" m, max locked slip="<<worst<<" m\n";
}

void deform() {
    PathMorph a{{},true,"corner0"};
    for(auto p:{V2(0,0),V2(20,0),V2(20,12),V2(0,12)}) a.knots.push_back({p,p,p});
    auto b=a;
    for(auto& k:b.knots) {k.point.x+=10;k.in.x+=10;k.out.x+=10;}
    auto c=a.blend(b,.5);
    CHECK(c.knots[0].point.x==5 && c.knots[1].out.x==25);
    auto bad=b;
    std::reverse(bad.knots.begin(),bad.knots.end());
    rejects([&]{a.blend(bad,.5);},"resample");
    bad.knots.pop_back();
    rejects([&]{a.blend(bad,.5);},"resample");
    auto base=std::vector<V3>{{0,0,0},{10,0,0},{5,10,0}};
    auto target=base;
    target[1].x=12;target[2].x=9;
    auto mesh=MeshMorph::blend(base,{target},{.25},false);
    CHECK(mesh[1].x==10.5);
    CHECK(MeshMorph::blend({V3(10)},{{V3(2)}},{.25},true)[0].x==10.5);
    FFD2D f{{V2(0),V2(0),V2(0),V2(8,4)}};
    CHECK(f.deform({5,5},{.5,.5})==V2(7,6));
    for(auto& k:c.knots) report["path"].push_back({k.point.x,k.point.y});
    for(auto p:mesh) report["mesh"].push_back({p.x,p.y});
    for(int j=0;j<=4;++j) for(int i=0;i<=4;++i) {
        V2 uv(i/4.,j/4.);
        V2 p=f.deform(10.*uv,uv);
        report["ffd"].push_back({p.x,p.y});
    }
}

void dynamics() {
    for(double z:{.999999,1.,1.000001}) {
        Spring1D s{1,0,10,z};
        s.advance(0,.1);
        CHECK(std::abs(s.x-2/std::exp(1.))<(z==1?1e-12:1e-6));
        auto v=s.v;
        s.advance(1,0);
        CHECK(s.v==v);
    }
    for(double z:{.4,1.,2.}) {
        Spring1D single{1,0,10,z};
        single.advance(0,1);
        for(int hz:{30,60,120}) {
            Spring1D s{1,0,10,z};
            for(int i=0;i<hz;++i) s.advance(0,1./hz);
            CHECK(std::abs(s.x-single.x)<1e-12 && std::abs(s.v-single.v)<1e-12);
        }
    }
    for(int hz:{60,120,240}) {
        EarChain chain;
        double worst=0;
        for(int i=0;i<10*hz;++i) {
            chain.step({0,-9.81},1./hz,16);
            worst=std::max(worst,chain.stretch());
        }
        CHECK(chain.points()[0]==V2(0));
        if(hz==120) CHECK(worst<=.02);
        report["step"].push_back({{"hz",hz},{"stretch",worst}});
        std::cout<<"XPBD "<<hz<<" Hz max relative stretch="<<worst<<"\n";
    }
    rejects([]{EarChain chain;chain.step({0,0},0);},"substep");
    EarChain chain;
    chain.step({1,-9.81});
    auto saved=chain;
    try {chain.step({1e250,0});CHECK(false);}
    catch(const std::overflow_error& e) {
        CHECK(std::string(e.what()).find("nonfinite constraint link 1")!=std::string::npos);
        CHECK(chain.points()==saved.points() && chain.display(.5)==saved.display(.5));
    }
    chain.step({2,-9.81});
    saved.step({2,-9.81});
    CHECK(chain.points()==saved.points());
    std::cout<<"nonfinite constraint rejected, pose and next step intact\n";
}

void interaction() {
    std::vector<InputSample> recording{{0,{1,0},.05,1},{100000,{1,0},.8,1},
        {200000,{1,0},.1,1},{300000,{1,0},1,1},{900000,{-1,0},.8,1}};
    auto drag=recording;
    for(auto& e:drag) e.drag=true;
    InputReplay baseline(recording,42),fallback(drag,42,false),off(recording,42);
    Behavior final;
    for(int i=0;i<=180;++i) {
        Time t=i*1000000LL/60;
        final=baseline.advance(t);
        auto b=fallback.advance(t),c=off.advance(t,false);
        CHECK(final.wind==b.wind && final.ear==b.ear && final.particles==b.particles);
        CHECK(final.breath==c.breath && final.head==c.head && final.blink==c.blink && c.particles.empty());
        if(i==120) CHECK(final.blink);
        report["replay"].push_back({t,final.wind,final.head,final.ear.back().x});
    }
    CHECK(baseline.events==std::vector<std::string>({"100000:wind","800000:return","900000:wind","1400000:return","2000000:blink"}));
    for(int i=0;i<10;++i) {
        InputReplay replay(recording,42);
        int hz=i%2?30:120;
        Behavior value;
        for(int j=0;j<=3*hz;++j) value=replay.advance(j*1000000LL/hz);
        CHECK(replay.events==baseline.events && value.ear==final.ear && value.particles==final.particles);
    }
    report["events"]=baseline.events;
    InputReplay jump(recording,42);
    jump.advance(3000000);
    CHECK(jump.events==baseline.events);
    auto resumed=baseline.advance(3600000000LL);
    CHECK(baseline.dropped>0 && std::isfinite(resumed.ear.back().x));
    CHECK(baseline.events.size()==1204);
    std::cout<<"10 replays matched, fallback and secondary switch OK\n";
}
}

int main(int argc,char** argv) try {
    mixer();graph();retarget();deform();dynamics();interaction();
    if(argc==2) {
        std::ofstream out(argv[1]);
        out<<report.dump(2)<<"\n";
        if(!out) throw std::runtime_error("cannot write lab report");
    }
} catch(const std::exception& e) {std::cerr<<e.what()<<"\n";return 1;}
