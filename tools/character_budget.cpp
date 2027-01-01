#include "optimize.hpp"
#include <fstream>
#include <iostream>
#include <json.hpp>
using namespace anim;
int main(int argc,char** argv)try{
    if(argc!=3)throw std::invalid_argument("character_budget <TRS.glb> <budget.json>");
    std::ifstream in(argv[1],std::ios::binary);if(!in)throw std::invalid_argument("missing TRS input");
    std::string raw{std::istreambuf_iterator<char>(in),{}};auto asset=GltfAdapter::read(raw);
    if(asset.clips.size()!=1)throw std::invalid_argument("one TRS clip required");
    auto& clip=asset.clips[0];auto& rig=asset.rig;
    auto fixed=ClipOptimizer{.001,.1,true,false}.compress(rig,clip),variable=ClipOptimizer{.001,.1,true,true}.compress(rig,clip);
    Time end=0;size_t rawBytes=0;std::vector<unsigned> widths;
    for(auto& t:clip.tracks){end=std::max(end,t.times.back());rawBytes+=t.times.size()*sizeof(Time)+t.values.size()*sizeof(V4);}
    for(auto& s:variable.segmented)if(s)widths.insert(widths.end(),s->precision.begin(),s->precision.end());
    double tip=0,angle=0;PoseSampler a,b;size_t sam=0;
    for(Time t=31;t<end;t+=2993){
        auto q=a.sample(rig,clip,t),w=b.sample(rig,variable.clip,t);
        auto ga=rig.fk(q),gb=rig.fk(w);++sam;
        for(size_t j=0;j<q.size();++j){tip=std::max(tip,glm::distance(V3(ga[j][3]),V3(gb[j][3])));
            auto d=glm::normalize(glm::inverse(q[j].r)*w[j].r);
            angle=std::max(angle,glm::degrees(2*std::atan2(glm::length(V3(d.x,d.y,d.z)),std::abs(d.w))));}
    }
    nlohmann::json report={{"scope","all source node transforms, TRS only; weights/morphs excluded explicitly"},{"name",clip.name},{"nodes",rig.ids.size()},
        {"tracks",clip.tracks.size()},{"offGridSamples",sam},{"nodeTransformsCompared",sam*rig.ids.size()},{"maxWorldSceneUnits",tip},{"maxLocalAngleDeg",angle},
        {"rawTimeDoubleTRSPayloadBytes",rawBytes},{"fixedPayloadBytes",fixed.bytes},{"adaptivePayloadBytes",variable.bytes},{"segmentWidths",widths}};
    std::ofstream out(argv[2]);out<<report.dump(2)<<"\n";std::cout<<report.dump()<<"\n";
    return tip<=.001&&angle<=.1?0:1;
}catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 2;}
