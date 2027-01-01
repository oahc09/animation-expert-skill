// Actual DeformBuffer endpoints (constructed from independent format conversion).
#include "deform.hpp"
#include <json.hpp>
#include <fstream>
#include <iostream>
using namespace anim;using J=nlohmann::json;
namespace {
V2 xy(const J& x){return {x.at(0).get<double>(),x.at(1).get<double>()};}
Mat affine(const J& x){Mat m(1);m[0][0]=x.at(0);m[0][1]=x.at(1);m[1][0]=x.at(2);m[1][1]=x.at(3);m[3][0]=x.at(4);m[3][1]=x.at(5);return m;}
}
int main(int argc,char**argv)try{
    if(argc!=2)throw std::invalid_argument("expected sample packet series");std::ifstream f(argv[1]);J batches;f>>batches;
    J result=J::array();std::optional<DeformBuffer> previous;
    for(const J& p:batches){
        if(!p.at("visible").get<bool>()){result.push_back({{"visible",false}});continue;}
        std::string owner=p.at("owner");std::vector<V2> bind,values;std::vector<Mat> worlds;
        std::vector<std::vector<LocalInfluence>> weights;
        for(auto&v:p.at("bind"))bind.push_back(xy(v));for(auto&v:p.at("values"))values.push_back(xy(v));
        for(auto&m:p.at("world"))worlds.push_back(affine(m));
        for(auto&r:p.at("weights")){std::vector<LocalInfluence> row;for(auto&w:r)row.push_back({w.at("bone"),xy(w.at("point")),{0,0},w.at("weight")});weights.push_back(row);}
        std::string mode=p.at("space");auto kind=mode=="AbsoluteBind"?DeformSpace::AbsoluteBind:mode=="InfluenceLocalDelta"?DeformSpace::InfluenceLocalDelta:throw std::invalid_argument("unknown mode");
        const auto def=kind==DeformSpace::AbsoluteBind?bind:std::vector<V2>(values.size(),V2(0));
        if(def.size()!=values.size())throw std::invalid_argument("count differs");
        // Keep only actual non-default spans. Adjacent spans are grouped, full spans are a separate control.
        std::vector<SparseSpan2D> spans;for(std::size_t i=0;i<values.size();++i){
            if(values[i]==def[i])continue;
            if(spans.empty()||spans.back().first+spans.back().values.size()!=i)spans.push_back({i,{}});
            spans.back().values.push_back(values[i]);}
        auto d=DeformBuffer::unpack(kind,owner,owner,def,spans);
        auto dense=DeformBuffer::unpack(kind,owner,owner,def,{{0,values}});
        Slot slot{p.at("slot"),owner,p.at("slotBone")};Attachment2D a{owner,"",owner,owner,bind.size(),true};
        auto vs=d.evaluate(slot,a,worlds,bind,weights);
        if(d.values!=dense.values||vs!=dense.evaluate(slot,a,worlds,bind,weights))throw std::logic_error("sparse/dense differ");
        bool stale=false;if(previous&&previous->owner!=owner){
            try{previous->evaluate(slot,a,worlds,bind,weights);}catch(const std::invalid_argument&){stale=true;}
            if(!stale)throw std::logic_error("stale owner accepted");}
        J coords=J::array(),areas=J::array();for(auto v:vs)coords.push_back({v.x,v.y});const auto indices=p["triangles"].get<std::vector<std::size_t>>();
        for(std::size_t i=0;i<indices.size();i+=3){auto u=vs.at(indices.at(i+1))-vs.at(indices.at(i));auto v=vs.at(indices.at(i+2))-vs.at(indices.at(i));areas.push_back(.5*(u.x*v.y-u.y*v.x));}
        result.push_back({{"worldVertices",coords},{"faceAreas",areas},{"spans",spans.size()},{"staleOwnerRejected",stale}});previous=d;
    }
    std::cout<<result.dump()<<'\n';
}catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}
