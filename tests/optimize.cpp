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
    auto optimized=ClipOptimizer{}.compress(rig,high);
    CHECK(optimized.clip.tracks[0].times.size()==101 && optimized.packed[0] && optimized.packed[1]);
    CHECK(optimized.error.fits(.001,.1));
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
