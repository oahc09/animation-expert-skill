#include "biped.hpp"
#include "dynamics.hpp"
#include "motion.hpp"
#include "optimize.hpp"
#include "frame.hpp"
#include "pose_json.hpp"
#include <fstream>
#include <iostream>
#include <cmath>
#include <algorithm>

using namespace anim;
using Json=nlohmann::json;
namespace {
using namespace lamb_scene;
using biped_scene::Runner;
using namespace pose_json;
Json wardrobe(const std::string& source,unsigned seed) {
    Json rows=Json::array();
    for(const std::string role:{"meadow","moor"}) {
        Json data=Json::parse(source);
        if(role=="moor") for(auto& bone:data["bones"]) {
            if(bone["id"]=="tipL" || bone["id"]=="tipR") bone["x"]=bone["x"].get<double>()*1.23;
            if(bone["id"]=="tail") bone["y"]=bone["y"].get<double>()+.10;
        }
        for(const auto& s:data["slots"])
            data["attachments"].push_back({{"id",s.at("attachment")}});
        data["attachments"].push_back({{"id","mint"}});
        for(auto name:{"wool-meadow","wool-moor","scarf-spring","scarf-summer","scarf-autumn","scarf-winter"})
            data["attachments"].push_back({{"id",name}});
        data["attachments"].push_back({{"id","unloaded-scarf"},{"ready",false}});
        Lamb actor(data.dump(),seed,false);
        for(int i=0;i<=163;++i) {
            Time time=(i*1000000LL+29)/30;auto behavior=actor.sample(time);
            if(i!=25 && i!=101 && i!=163) continue;
            for(const std::string season:{"spring","summer","autumn","winter"}) {
                Rig2D dressed=actor.rig;
                auto& slots=dressed.layers;
                auto& original=actor.rig.layers;
                slots.composeSkin(SkinMatch::Layered,{},{},{{{"wool","wool-"+role},{"scarf","scarf-"+season}}});
                auto snapshot=slots.draw();auto epoch=slots.appearanceRevision;bool rejected=false;
                try {slots.composeSkin(SkinMatch::Layered,{},{},{{{"wool","cream"},{"scarf","unloaded-scarf"}}});}
                catch(const std::invalid_argument&) {rejected=true;}
                if(!rejected || slots.appearanceRevision!=epoch || snapshot.size()!=slots.draw().size())
                    throw std::logic_error("non-atomic wardrobe rollback");
                for(std::size_t j=0;j<snapshot.size();++j)
                    if(snapshot[j].attachment!=slots.draw()[j].attachment) throw std::logic_error("partially applied wardrobe");
                if(dressed.world!=actor.rig.world || original.slots.at(1).attachment!="cream")
                    throw std::logic_error("wardrobe mutated pose or shared instance");
                Json r={{"role",role},{"season",season},{"action",i==25?"breathe":i==101?"wind":"tap"},
                    {"atUs",std::to_string(time)},{"state",actor.graph.state()},{"wind",behavior.wind},
                    {"eye",behavior.blink?1:0},{"rollback",true},{"poseUnchanged",true},{"particles",Json::array()}};
                addBones(r,dressed.bones,dressed.world);
                for(auto& s:slots.draw()) r["slots"].push_back(s.attachment);
                for(auto p:behavior.particles) r["particles"].push_back({p.x,p.y});
                rows.push_back(std::move(r));
            }
        }
    }
    return rows;
}
Json responsive(const std::string& source, const Json& controls) {
    Rig2D rig=Rig2D::parse(source);Json frames=Json::array();double last=-1;
    for(const auto& row:controls) {
        double t=row.at("t"),ear=row.at("ear"),kick=row.at("kick"),pulse=row.at("pulse");
        if(!std::isfinite(t)||t<=last||ear<0||ear>1||kick<0||kick>1||pulse<0||pulse>1)
            throw std::invalid_argument("invalid derived pose control or timestamp");
        last=t;auto p=rig.bones.rest;
        p[0].t.y+=.19*kick+.045*pulse;p[0].r=zrot(.08*kick);
        p[1].t.y+=.022*std::sin(t*3.5);p[1].r=zrot(-.11*ear);
        p[2].r=zrot(.12-1.02*ear-.22*kick);p[3].r=zrot(-.12-.63*ear+.22*kick);
        rig.update(p);Json frame=row;
        frame["wind"]=ear;frame["eye"]=0;frame["particles"]=Json::array();
        for(const auto& slot:rig.layers.draw())frame["slots"].push_back(slot.attachment);
        addBones(frame,rig.bones,rig.world);frames.push_back(std::move(frame));
    }return frames;
}
Json replay(char id,unsigned seed,const std::string& lamb,const std::string& disabled) {
    Lamb sheep(lamb,seed,id=='D');
    Runner runner;
    runner.noIK=disabled=="ik";
    runner.noRoot=disabled=="root";
    runner.noCompression=disabled=="compression";
    if(runner.noCompression) runner.bake=BakeClip(runner.src,runner.raw,1000000,32);
    FrameSampler sequence=FrameSampler::fixed(60,30);
    Clock clock;
    int generation=1;
    Json frames=Json::array();
    int end=id=='A'?96:id=='C'?120:210;
    for(int i=0;i<=end;++i) {
        // Round toward increasing logical time, including on the reverse leg.
        bool reverse=id=='A' && i>24 && i<36;
        Time at=(i*1000000LL+(reverse?0:29))/30;
        Json f={{"atUs",std::to_string(at)},{"events",Json::array()},{"dispose","keep"},
                {"mask",Json::array()},{"joints",Json::object()}};
        auto event=[&](const char* name){f["events"].push_back(name);};
        if(id=='A') {
            if(i==24) {clock.speed(at,-1);event("reverse");}
            if(i==36) {clock.seek(at,1600000);clock.speed(at,1);event("seek");}
            if(i==48) {++generation; event("surface");}
        }
        if(id=='D') {
            if(i==45) {clock.speed(at,0);event("pause");}
            if(i==60) {clock.speed(at,1);event("resume");}
            if(i==105) {++generation;event("trim");}
            if(i==150) {++generation;event("recreate");}
        }
        Time local=clock.at(at);
        f["logicalUs"]=std::to_string(local);
        f["frame"]=sequence.sample(local);
        f["generation"]=generation;
        f["uploadedGeneration"]=generation;
        if(id=='B' || id=='D') {
            auto b=sheep.sample(local);
            for(auto& eventName:sheep.events) f["events"].push_back(eventName);
            addBones(f,sheep.rig.bones,sheep.rig.world);
            f["phaseUs"]=std::to_string(local%2000000);
            f["wind"]=b.wind;
            f["state"]=sheep.graph.state();
            f["eye"]=b.blink?1:0;
            for(auto& s:sheep.rig.layers.draw()) f["slots"].push_back(s.attachment);
            for(auto p:b.particles) f["particles"].push_back({p.x,p.y});
            f["mask"]={1,1,1};
            if(id=='B') f["frame"]=f["eye"];
        }
        if(id=='C') {
            auto pose=runner.sample(local);
            f["events"]=pose.events;
            f["state"]=pose.running?"run":"walk";
            f["baked"]=pose.baked;
            f["phaseUs"]=std::to_string(pose.phase);
            f["footSlipM"]=pose.slip;
            f["lock"]=!runner.noIK;
            for(int variant=0;variant<2;++variant) {
                std::string prefix=variant?"long.":"base.";
                addBones(f,variant?runner.longLeg:runner.src,pose.worlds[variant],prefix);
                auto& root=pose.roots[variant];
                f["roots"][prefix]={{"p",xyz(root.t)},{"q",{root.r.x,root.r.y,root.r.z,root.r.w}}};
            }
            f["mask"]={0,1,1};
        }
        if(id=='D' && disabled!="crystal") {
            TRS prop{{.82+.06*std::sin(local/4e5),.64+.08*std::sin(local/3e5),0},
                glm::angleAxis(local/6e5,V3(0,1,0))*zrot(.2)};
            f["joints"]["crystal"]=joint(prop.matrix());
        }
        frames.push_back(std::move(f));
    }
    return frames;
}
}
int main(int argc,char** argv) try {
    if(argc!=5) throw std::invalid_argument("case seed rig disabled");
    std::ifstream input(argv[3]);
    if(!input) throw std::invalid_argument("missing lamb rig");
    std::string text{std::istreambuf_iterator<char>(input),{}};
    if(std::string(argv[1])=="wardrobe") std::cout<<wardrobe(text,std::stoul(argv[2])).dump();
    else if(std::string(argv[1])=="responsive")std::cout<<responsive(text,Json::parse(std::cin)).dump();
    else std::cout<<replay(argv[1][0],std::stoul(argv[2]),text,argv[4]).dump();
} catch(const std::exception& e) {std::cerr<<e.what()<<"\n"; return 1;}
