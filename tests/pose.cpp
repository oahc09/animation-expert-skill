#include "rig_checks.hpp"
#include "gltf.hpp"
#include <random>
using namespace anim;
int main(int argc,char** argv) try {
    CHECK(argc==2);
    auto raw=readFile(std::string(argv[1])+"/arm.gltf");
    auto asset=GltfAdapter::read(raw);
    auto& rig=asset.rig;
    auto& clip=asset.clips.at(0);
    auto& mesh=asset.meshes.at(0);
    auto& skin=asset.skins.at(mesh.skin);
    CHECK(skin.joints==Order({1,0}) && mesh.positions.size()==3);
    auto world=rig.fk(rig.rest);
    auto palette=SkinCPU::palette(skin,world,world[mesh.node]);
    for(std::size_t i=0;i<mesh.positions.size();++i) {
        auto p=mesh.positions[i];
        CHECK(SkinCPU::vertex(p,palette,mesh.weights[i],0).full==p);
    }
    PoseSampler sampler;
    auto mid=sampler.sample(rig,clip,1000000);
    CHECK(mid[0].t.x==.75 && mid[1].s.x==1 && mid[1].r.w==1);
    CHECK(sampler.sample(rig,clip,2000000)[1].s.x==2);
    std::mt19937 rng(42);
    double worst=0;
    for(int i=0;i<1000;++i) {
        Time t=int(rng()%2400001)-200000;
        auto a=sampler.sample(rig,clip,t);
        auto b=sampler.sample(rig,clip,t,false);
        CHECK(a[0].t==b[0].t && a[1].s==b[1].s && a[1].r==b[1].r);
        CHECK(std::abs(a[1].r.w)==1);
        double u=glm::clamp(t/2e6,0.,1.);
        worst=std::max(worst,std::abs(a[0].t.x-(2*u-u*u)));
    }
    CHECK(worst<1e-12);
    std::cout<<"1000 seeks, cached == baseline, max polynomial error="<<worst<<"\n";
    clip.tracks[0].times.back()=1000000;
    ++clip.version;
    CHECK(sampler.sample(rig,clip,1000000)[0].t.x==1);
    auto edit=[&](const std::string& old,const std::string& sub) {
        auto copy=raw;
        copy.replace(copy.find(old),old.size(),sub);
        return GltfAdapter::read(copy);
    };
    auto noBind=edit("\"inverseBindMatrices\": 4","\"extras\": {}");
    CHECK(noBind.skins[0].inverseBind[0]==Mat(1));
    rejects([&]{edit("\"byteLength\": 8","\"byteLength\": 8, \"byteStride\": 3");},"byteStride");
    rejects([&]{edit("\"bufferView\": 0","\"bufferView\": 99");},"index");
    auto joints=raw.find("\"joints\":");
    auto start=raw.find('[',joints);
    rejects([&]{edit(raw.substr(start,raw.find(']',start)-start+1),"[1]");},"JOINTS index");
    rejects([&]{edit("\"asset\":","\"extensionsRequired\":[\"EXT_unknown\"],\"asset\":");},"EXT_unknown");
} catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
