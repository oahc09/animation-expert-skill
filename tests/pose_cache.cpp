#include "pose_cache.hpp"
#include "rig.hpp"
#include <cstring>
#include <iostream>
#include <stdexcept>
using namespace anim;
#define CHECK(x) do{if(!(x))throw std::runtime_error(#x);}while(false)
namespace {
CacheBytes buildActual(const Rig& rig,const PlaybackStamp& s){
    auto pose=rig.rest;
    pose[0].r=glm::angleAxis(.000001*s.phaseUs+(s.blend=="walk"?.2:.0),V3(0,0,1));
    pose[1].t.x+=s.inputVersion*.02;
    auto world=rig.fk(pose);auto point=V3(world[1]*V4(s.skin=="winter"?.8:.3,s.topology=="long"?.25:.1,0,1));
    CacheBytes b(3*sizeof(double));std::memcpy(b.data(),&point[0],b.size());return b;
}
}
int main(){
    Rig rig;rig.ids={"root","ear"};rig.parent={-1,0};rig.rest.resize(2);rig.rest[1].t={1,0,0};rig.prepare();
    PoseCache c(192);PlaybackStamp a;a.clip="idle";a.rig="sheep";a.skin="summer";a.topology="base";a.resourceGeneration=1;
    std::size_t checks=0;
    auto geom=[&](const auto& s,bool force=false){
        auto ptr=c.acquire(CacheLayer::Geometry,s,force,[&]{return buildActual(rig,s);});
        CHECK(*ptr==buildActual(rig,s));++checks;return ptr;
    };
    auto zero=geom(a);CHECK(geom(a)==zero);
    auto b=a;b.phaseUs=1;CHECK(*geom(b)!=*zero);b.phaseUs=1000000;CHECK(*geom(b)!=*zero);
    b=a;b.skin="winter";CHECK(*geom(b)!=*zero);b.blend="walk";CHECK(*geom(b)!=*zero);
    b.topology="long";CHECK(*geom(b)!=*zero);b.inputVersion=3;CHECK(*geom(b)!=*zero);
    auto noop=[&]{return CacheBytes{1};};
    for(auto layer:{CacheLayer::Cursor,CacheLayer::LocalPose,CacheLayer::Palette}){
        auto first=c.acquire(layer,a,false,noop);auto skin=a;skin.skin="winter";auto second=c.acquire(layer,skin,false,noop);
        CHECK((first==second)==(layer!=CacheLayer::Palette));
        auto topo=a;topo.topology="long";CHECK(c.acquire(layer,topo,false,noop)==first);
    }
    auto left=a;left.externalIK=true;left.inputVersion=1;left.driverIdentity="left";auto right=left;right.driverIdentity="right";
    auto lh=c.acquire(CacheLayer::LocalPose,left,false,noop),rh=c.acquire(CacheLayer::LocalPose,right,false,noop);
    CHECK(lh!=rh);CHECK(c.acquire(CacheLayer::LocalPose,left,false,noop)==lh);
    for(unsigned i=0;i<4;++i){
        b=a;b.externalIK=i==0;b.physics=i==1;b.nested=i==2;b.shorterThanSample=i==3;
        auto h=c.counters().hits;CHECK(geom(b)!=geom(b));CHECK(c.counters().hits==h);
    }
    // Two fully independent instances change dress while blending. A cached geometry from
    // another outfit or input version must never replace the forced-native evaluation.
    PoseCache blended(16*1024);
    for(int i=0;i<=12;++i){
        auto left=a;left.phaseUs=i*8333;left.blend="walk";left.blendVersion=7;left.skin=i<4||i>=9?"summer":"winter";
        auto right=left;right.skin=left.skin=="summer"?"winter":"summer";
        auto sample=[&](const auto& state,bool realtime){return blended.acquire(CacheLayer::Geometry,state,realtime,[&]{return buildActual(rig,state);});};
        const auto x=sample(left,false),y=sample(right,false);
        CHECK(*x==*sample(left,true)&&*y==*sample(right,true)&&*x!=*y);
        CHECK(x==sample(left,false)&&y==sample(right,false));
    }
    CHECK(blended.counters().hits==26&&blended.counters().misses==26&&blended.counters().bypasses==26);
    CHECK(geom(a,true)!=zero);
    PoseCache small(24);auto hold=small.acquire(CacheLayer::Geometry,a,false,[&]{return buildActual(rig,a);});
    auto next=a;next.resourceGeneration=2;small.invalidateGeneration(2);
    CHECK(small.counters().resident==24);
    auto live=small.acquire(CacheLayer::Geometry,next,false,[&]{return buildActual(rig,next);});
    CHECK(small.counters().bypasses==1&&small.counters().resident==24);hold.reset();
    auto admitted=small.acquire(CacheLayer::Geometry,next,false,[&]{return buildActual(rig,next);});
    CHECK(small.counters().evictions==1&&small.counters().resident==24&&live!=admitted);
    // Replay consumers advance event cursors outside geometry caching: sampled geometry may be shared, events may not.
    std::vector<Time> emitted;Timeline line(10,{5});
    EventCursor ea,eb;
    for(Time t:{0,5,10}){a.phaseUs=t;geom(a);geom(a);auto u=ea.advance(line,t),v=eb.advance(line,t);if(u.total)emitted.push_back(t);CHECK(u.times==v.times);}
    CHECK(emitted==std::vector<Time>{5});std::cout<<"Independent FK geometry comparisons="<<checks<<" hits="<<c.counters().hits<<" bypass="<<c.counters().bypasses<<" payload-peak="<<c.counters().peak<<"/192.\n";
}
