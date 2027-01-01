#include "deform.hpp"
#include <cmath>
#include <stdexcept>

namespace anim {
namespace {
double area(const std::vector<Knot>& path) {
    // Integrate x dy - y dx over cubic segments (degree <= 5).
    double sum=0;
    for(std::size_t i=0;i<path.size();++i) {
        auto& p=path[i];
        auto& q=path[(i+1)%path.size()];
        std::array<V2,4> c{p.point,3.*(p.out-p.point),3.*(q.in-2.*p.out+p.point),
                           q.point-3.*q.in+3.*p.out-p.point};
        for(int j=0;j<4;++j) for(int k=1;k<4;++k)
            sum+=k*(c[j].x*c[k].y-c[j].y*c[k].x)/(j+k);
    }
    return sum/2;
}
}
PathMorph PathMorph::blend(const PathMorph& target,double weight) const {
    if(!std::isfinite(weight) || knots.size()<2 || knots.size()!=target.knots.size() ||
       closed!=target.closed || (closed && (startId.empty() || startId!=target.startId ||
       !(area(knots)*area(target.knots)>0))))
        throw std::invalid_argument("path topology, winding or start mismatch: align and resample");
    auto result=*this;
    for(std::size_t i=0;i<knots.size();++i) {
        auto& a=knots[i];
        auto& b=target.knots[i];
        result.knots[i]={glm::mix(a.point,b.point,weight),glm::mix(a.in,b.in,weight),glm::mix(a.out,b.out,weight)};
    }
    return result;
}
std::vector<V3> MeshMorph::blend(const std::vector<V3>& base,
    const std::vector<std::vector<V3>>& targets,const std::vector<double>& weights,bool relative) {
    if(weights.size()!=targets.size()) throw std::invalid_argument("morph count");
    auto out=base;
    for(std::size_t i=0;i<targets.size();++i) {
        if(targets[i].size()!=base.size() || !std::isfinite(weights[i]))
            throw std::invalid_argument("morph topology or weight");
        for(std::size_t v=0;v<base.size();++v)
            out[v]+=weights[i]*(relative?targets[i][v]:targets[i][v]-base[v]);
    }
    return out;
}
V2 FFD2D::deform(V2 point,V2 uv) const {
    if(!(uv.x>=0 && uv.x<=1 && uv.y>=0 && uv.y<=1)) throw std::invalid_argument("FFD coordinates");
    return point+glm::mix(glm::mix(offsets[0],offsets[1],uv.x),
                          glm::mix(offsets[2],offsets[3],uv.x),uv.y);
}
}
