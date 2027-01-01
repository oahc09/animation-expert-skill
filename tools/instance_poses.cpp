#include "optimize.hpp"
#include "pose_cache.hpp"
#include <json.hpp>
#include <cmath>
#include <cstring>
#include <fstream>
#include <iostream>
using namespace anim;
using Json=nlohmann::json;
int main(int argc,char** argv)try{
    if(argc!=5)throw std::invalid_argument("rig count stagger baked");
    std::ifstream in(argv[1]);if(!in)throw std::invalid_argument("missing rig");
    const std::string text{std::istreambuf_iterator<char>(in),{}};auto scene=Rig2D::parse(text);
    int count=std::stoi(argv[2]);if(count!=1&&count!=16&&count!=64)throw std::invalid_argument("expected 1,16,64");
    bool stagger=std::string(argv[3])=="stagger",baked=std::string(argv[4])=="bake";
    Track ear{2,Property::Rotation,Interpolation::Linear};Track earR{3,Property::Rotation,Interpolation::Linear};
    Track breathe{1,Property::Translation,Interpolation::Linear};
    for(int i=0;i<=8;++i){Time t=i*125000;double a=.57*std::sin(i*.7853981633974483);
        for(auto* tr:{&ear,&earR,&breathe})tr->times.push_back(t);
        ear.values.emplace_back(0,0,std::sin(a/2),std::cos(a/2));earR.values.emplace_back(0,0,std::sin(-a/2),std::cos(a/2));
        V3 base=scene.bones.rest[1].t;breathe.values.emplace_back(base+V3(0,.045*std::cos(i*.7853981633974483),0),0);
    }
    Clip clip{"ears",{ear,earR,breathe}};BakeClip bake(scene.bones,clip,1000000,32);PoseSampler sampler;
    auto id=[&](std::string name){auto it=std::find(scene.bones.ids.begin(),scene.bones.ids.end(),name);if(it==scene.bones.ids.end())throw std::logic_error("lost bone");return it-scene.bones.ids.begin();};
    const std::array<int,5> idx={int(id("body")),int(id("earL")),int(id("tipL")),int(id("earR")),int(id("tipR"))};
    auto build=[&](Time t,bool bakedPath){
        auto pose=bakedPath?bake.sample(t):sampler.sample(scene.bones,clip,t,false);scene.update(pose);
        std::array<float,10> value{};for(int k=0;k<5;++k){auto p=scene.world[idx[k]][3];value[k*2]=float(p.x);value[k*2+1]=float(p.y);}
        CacheBytes b(sizeof(value));std::memcpy(b.data(),value.data(),sizeof(value));return b;
    };
    PoseCache cache(40960);Json records=Json::array();double maxDelta=0;int calls=0;
    for(int i=0;i<count;++i){
        Time t=stagger?(183027+7919*i)%1000000:183027;Json both=Json::array();
        for(auto at:{t-16667,t}){
            PlaybackStamp p;p.clip=clip.name;p.rig="authored-lamb";p.phaseUs=at;p.resourceGeneration=1;p.blend=baked?"bake":"live";
            auto truth=build(at,false);auto selected=cache.acquire(CacheLayer::Geometry,p,false,[&]{++calls;return build(at,baked);});
            auto uncached=cache.acquire(CacheLayer::Geometry,p,true,[&]{return build(at,baked);});
            if(*selected!=*uncached)throw std::logic_error("cache output diverged");
            std::array<float,10> exact,obtained;std::memcpy(exact.data(),truth.data(),sizeof(exact));std::memcpy(obtained.data(),selected->data(),sizeof(obtained));
            for(int k=0;k<10;++k)maxDelta=std::max(maxDelta,std::abs(double(exact[k]-obtained[k])));
            both.push_back(obtained);
        }records.push_back(std::move(both));
    }
    auto c=cache.counters();std::cout<<Json{{"samples",records},{"count",count},{"hits",c.hits},{"misses",c.misses},{"builders",calls},{"peakPayload",c.peak},{"budget",40960},{"maxLiveVsBake",maxDelta}}.dump();
}catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
