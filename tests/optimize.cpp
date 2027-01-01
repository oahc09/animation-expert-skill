#include "rig_checks.hpp"
#include "optimize.hpp"
#include <cmath>
using namespace anim;
int main(int argc,char** argv) try {
    Capabilities cap{260,128,4};
    CHECK(cap.choose(64)==PalettePath::Uniform && cap.choose(65)==PalettePath::Texture);
    CHECK(cap.choose(128)==PalettePath::Texture && cap.choose(129)==PalettePath::CPU);
    cap.vertexTextures=0;
    CHECK(cap.choose(65)==PalettePath::CPU);
    Rig rig{{"root","tip"},{-1,0},Pose(2)};
    rig.rest[1].t.x=1;
    rig.prepare();
    Track t{0,Property::Translation,Interpolation::Linear};
    Track q{0,Property::Rotation,Interpolation::Linear};
    Track s{1,Property::Scale,Interpolation::Linear};
    for(int i=0;i<=100;++i) {
        double u=i/100.;
        t.times.push_back(i*10000);t.values.emplace_back(u,0,0,0);
        q.times.push_back(i*10000);q.values.emplace_back(0,0,std::sin(u*.5),std::cos(u*.5));
        s.times.push_back(i*10000);s.values.emplace_back(1,1,1,0);
    }
    Clip clip{"walk",{t,q,s}};
    BakeClip bake(rig,clip,1000000,30);
    LodPlayer player(Timeline(1000000,{100000,750000}));
    auto first=player.advance(250000,rig,clip,bake,false,false);
    auto swap=player.advance(250000,rig,clip,bake,true,false);
    CHECK(swap.baked && first.phase==swap.phase && first.hits.total==1 && swap.hits.total==0);
    CHECK(glm::distance(first.pose[0].t,swap.pose[0].t)<1e-6);
    CHECK(!player.advance(250000,rig,clip,bake,true,true).baked);
    std::uint64_t count=1;
    for(int i=26;i<=500;++i)
        count+=player.advance(i*10000,rig,clip,bake,i%2,false,i%3?66667:1).hits.total;
    CHECK(count==10);
    auto linear=ClipOptimizer{}.compress(rig,clip);
    CHECK(linear.clip.tracks[0].times.size()==2 && linear.clip.tracks[1].times.size()==2);
    CHECK(linear.clip.tracks[2].times.size()==1);
    std::cout<<"linear 101 -> 2, scale -> 1, payload="<<linear.bytes<<" events="<<count<<"\n";
    for(int i=0;i<=100;++i) {
        t.values[i].x=i%2?.1:0;
        double a=.4*std::sin(i*.7);
        q.values[i]={0,0,std::sin(a),std::cos(a)};
    }
    Clip high{"high",{t,q}};
    auto optimized=ClipOptimizer{.001,.1,true}.compress(rig,high);
    CHECK(optimized.clip.tracks[0].times.size()==101 && optimized.packed[0] && optimized.packed[1]);
    CHECK(optimized.error.fits(.001,.1));
    CHECK(optimized.packed[1]->rotations.size()==101*7 && optimized.packed[1]->values.empty());
    CHECK(optimized.packed[1]->bytes()==16+101*9);
    auto bad=*optimized.packed[1];bad.rotations[0]=4;
    rejects([&]{bad.decode(0,Property::Rotation);},"pivot");
    auto damaged=*optimized.packed[1];damaged.rotations.pop_back();
    rejects([&]{damaged.decode(0,Property::Rotation);},"layout");
    auto T=optimized.clip.tracks[1];
    for(std::size_t i=1;i<T.values.size();++i) CHECK(glm::dot(T.values[i-1],T.values[i])>=0.);
    // Cross component pivots, negate arbitrary key signs, then use an independent dense
    // rotation metric and a 1 m tip. This probe is not the optimizer's own sampling grid.
    Track spin{0,Property::Rotation,Interpolation::Linear};
    for(int i=0;i<241;++i) {
        double u=double(i)/240.;V3 a=glm::normalize(V3(std::cos(8*u),std::sin(6*u),.3+u));
        auto rot=glm::angleAxis(7*u+.08*std::sin(47*u),a);V4 value(rot.x,rot.y,rot.z,rot.w);
        spin.times.push_back(10000*i);spin.values.push_back(i%3?value:-value);
    }
    Clip source{"spin",{spin}};auto reduced=ClipOptimizer{.001,.1,true}.compress(rig,source);
    CHECK(reduced.packed[0] && !reduced.packed[0]->rotations.empty());
    PoseSampler oldSampler,newSampler;double maxTip=0,maxDegrees=0;
    for(Time us=73;us<2400000;us+=1307) {
        auto a=oldSampler.sample(rig,source,us),b=newSampler.sample(rig,reduced.clip,us);
        auto tip=V3(1,0,0);maxTip=std::max(maxTip,glm::distance(a[0].r*tip,b[0].r*tip));
        auto rel=glm::normalize(glm::inverse(a[0].r)*b[0].r);
        maxDegrees=std::max(maxDegrees,glm::degrees(2*std::atan2(glm::length(V3(rel.x,rel.y,rel.z)),std::abs(rel.w))));
    }
    std::cout<<"sampled smallest-three max tip="<<maxTip<<" m, angular="<<maxDegrees
             <<" deg, bytes="<<reduced.packed[0]->bytes()<<"\n";
    CHECK(maxTip<=.001 && maxDegrees<=.1);
    auto strict=ClipOptimizer{0,0,true}.compress(rig,source);CHECK(!strict.packed[0]);
    if(argc==2) {
        std::ofstream csv(argv[1]);
        csv<<"budget_mm,bytes,world_mm,angle_deg\n";
        for(double mm:{.01,.05,.1,.25,.5,.75,1.}) {
            auto candidate=ClipOptimizer{mm/1000.,.1}.compress(rig,high);
            csv<<mm<<","<<candidate.bytes<<","<<candidate.error.world*1000<<","
               <<candidate.error.degrees<<"\n";
        }
        CHECK(csv.good());
    }
    std::cout<<"high keys=101 payload="<<optimized.bytes<<" tip="<<optimized.error.world
             <<" m angle="<<optimized.error.degrees<<" deg\n";
    t.times[1]=1;
    CHECK(!ClipOptimizer{}.compress(rig,Clip{"collision",{t}}).packed[0]);
    rejects([&]{BakeClip bad(rig,clip,1,30);},"bake");
} catch(const std::exception& e) {std::cerr<<e.what()<<"\n";return 1;}
