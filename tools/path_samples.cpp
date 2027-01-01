#include "curve.hpp"
#include <json.hpp>
#include <fstream>
#include <iostream>
using Json=nlohmann::json;
// Read a bounded, already-resolved world-space cubic chain; percentages are NOT source-keyframe times.
int main(int argc,char** argv) try {
    if(argc!=2) throw std::invalid_argument("path_samples <request.json>");
    Json req;std::ifstream(argv[1])>>req;
    const auto& points=req.at("points");const auto& distances=req.at("fractions");
    if(!points.is_array()||points.size()<4||points.size()>193||(points.size()-1)%3!=0||!distances.is_array()||distances.size()>1024)throw std::invalid_argument("invalid cubic points or fraction count");
    std::vector<std::array<anim::Point,4>> curves;
    for(std::size_t i=0;i+3<points.size();i+=3){
        std::array<anim::Point,4> curve{};
        for(int j=0;j<4;j++){const auto& p=points[i+j];if(!p.is_array()||p.size()!=2)throw std::invalid_argument("point must be [x,y]");curve[j]={p[0].get<double>(),p[1].get<double>()};}
        curves.push_back(curve);
    }
    anim::PathSampler path(curves,req.value("closed",false));Json out;out["length"]=path.length();out["rows"]=Json::array();anim::Point previous{1,0};
    for(const auto& v:distances){double f=v.get<double>();const auto r=path.at(f*path.length(),previous);previous=r.tangent;
        out["rows"].push_back({{"fraction",f},{"point",{r.position.x,r.position.y}},{"tangent",{r.tangent.x,r.tangent.y}},{"segment",r.segment},{"fallback",r.usedPreviousTangent}});}
    std::cout<<out.dump()<<'\n';
} catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
