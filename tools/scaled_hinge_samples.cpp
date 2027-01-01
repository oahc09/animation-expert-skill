#include "scaled_hinge.hpp"
#include <json.hpp>
#include <fstream>
#include <iostream>
using namespace anim;using J=nlohmann::json;
V2 v(const J&x){return V2{x.at(0).get<double>(),x.at(1).get<double>()};}
int main(int argc,char**argv)try{
 if(argc!=2)throw std::invalid_argument("expected JSON array");std::ifstream f(argv[1]);J rows;f>>rows;J results=J::array();
 for(const auto&r:rows){
    Mat m(1);auto p=r.at("parent");m[0][0]=p[0];m[0][1]=p[1];m[1][0]=p[2];m[1][1]=p[3];m[3][0]=p[4];m[3][1]=p[5];
    auto h=solveScaledHinge2D(m,v(r.at("root")),r["a"],r["b"],v(r["scale"]),v(r["target"]),r.value("side",1),r.value("previousElbow",0.),r.value("previousShoulder",0.));
    results.push_back({{"joint",{h.joint.x,h.joint.y}},{"tip",{h.tip.x,h.tip.y}},{"angles",{h.shoulder,h.elbow}},{"worldResidual",h.worldResidual},{"reachable",h.reachable},{"radiusRange",{h.minRadius,h.maxRadius}},{"branchCount",h.branchCount}});
 }std::cout<<results.dump()<<'\n';
}catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}
