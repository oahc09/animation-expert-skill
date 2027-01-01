#include "deform.hpp"
#include <cmath>
#include <algorithm>
#include <limits>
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

namespace {
bool finite2(V2 v) {return std::isfinite(v.x) && std::isfinite(v.y);}
}
V2 transformDelta(const Mat& m,V2 delta) {
    if(!finite2(delta)) throw std::invalid_argument("nonfinite delta");
    V2 r=V2(m*V4(delta,0,0));
    if(!finite2(r)) throw std::invalid_argument("nonfinite transformed delta");return r;
}
DeformBuffer DeformBuffer::unpack(DeformSpace space,std::string owner,std::string topology,
        const std::vector<V2>& defaults,const std::vector<SparseSpan2D>& spans) {
    if(owner.empty() || topology.empty()) throw std::invalid_argument("missing deform identity");
    DeformBuffer result{space,std::move(owner),std::move(topology),defaults};
    for(auto& p:result.values) {
        if(!finite2(p)) throw std::invalid_argument("nonfinite bind");
        if(space!=DeformSpace::AbsoluteBind) p=V2(0);
    }
    std::size_t end=0;
    for(auto& s:spans) {
        if(s.values.empty() || s.first<end || s.first>defaults.size() || s.values.size()>defaults.size()-s.first)
            throw std::invalid_argument("overlapping, empty or out-of-range deform span");
        for(std::size_t i=0;i<s.values.size();++i) {
            if(!finite2(s.values[i])) throw std::invalid_argument("nonfinite span");
            result.values[s.first+i]=s.values[i];
        }
        end=s.first+s.values.size();
    }
    return result;
}
void DeformBuffer::requireOwner(const std::string& ownerId,const std::string& topologyId) const {
    if(owner!=ownerId || topology!=topologyId) throw std::invalid_argument("stale deform owner/topology");
}
std::vector<V2> DeformBuffer::evaluate(const Slot& slot,const Attachment2D& attachment,const std::vector<Mat>& world,
        const std::vector<V2>& bind,const std::vector<std::vector<LocalInfluence>>& weights) const {
    requireOwner(attachment.owner,attachment.topology);
    if(slot.attachment!=attachment.id || !attachment.ready) throw std::invalid_argument("stale or unready slot attachment");
    if(weights.size()!=bind.size() || attachment.pointCount!=bind.size()) throw std::invalid_argument("deform vertex count mismatch");
    std::vector<V2> out;out.reserve(bind.size());std::size_t cursor=0;
    if(space!=DeformSpace::InfluenceLocalDelta && values.size()!=bind.size()) throw std::invalid_argument("deform count");
    for(std::size_t i=0;i<bind.size();++i) {
        if(space==DeformSpace::AbsoluteBind && !weights[i].empty()) throw std::invalid_argument("absolute bind requires unweighted");
        auto local=weights[i];
        if(space==DeformSpace::InfluenceLocalDelta) {
            if(local.empty() || cursor>values.size() || local.size()>values.size()-cursor)
                throw std::invalid_argument("deform influence count");
            for(auto& w:local) w.offset+=values[cursor++];
        }
        auto p=Mesh2D::vertex(world,slot.bone,bind[i],
            space==DeformSpace::AbsoluteBind?std::optional<V2>(values[i]):std::nullopt,local);
        out.push_back(space==DeformSpace::WorldCorrection?p+values[i]:p);
    }
    if(space==DeformSpace::InfluenceLocalDelta && cursor!=values.size()) throw std::invalid_argument("unused deform influences");
    return out;
}
ParameterGrid ParameterGrid::build(const std::vector<GridPoint>& points) {
    if(points.empty()) throw std::invalid_argument("empty parameter grid");
    ParameterGrid p;
    for(auto& v:points) {
        if(!finite2(v.key)||!finite2(v.delta)) throw std::invalid_argument("nonfinite parameter key");
        if(!p.keys.emplace(std::make_pair(v.key.x,v.key.y),v.delta).second)
            throw std::invalid_argument("duplicate parameter key");
        p.x.push_back(v.key.x);p.y.push_back(v.key.y);
    }
    for(auto axis:{&p.x,&p.y}) {
        std::sort(axis->begin(),axis->end());
        axis->erase(std::unique(axis->begin(),axis->end()),axis->end());
    }
    return p;
}
V2 ParameterGrid::sample(V2 p,GridBounds bounds,bool* missing) const {
    if(!finite2(p)||keys.empty()) throw std::invalid_argument("missing grid or nonfinite input");
    if(missing) *missing=false;
    auto bracket=[bounds](const std::vector<double>& axis,double v) {
        if(axis.size()==1)return std::array<double,3>{axis[0],axis[0],0};
        auto i=std::upper_bound(axis.begin(),axis.end(),v)-axis.begin();
        i=std::clamp<decltype(i)>(i,1,axis.size()-1);
        double t=(v-axis[i-1])/(axis[i]-axis[i-1]);
        return std::array<double,3>{axis[i-1],axis[i],bounds==GridBounds::Clamp?std::clamp(t,0.,1.):t};
    };
    auto a=bracket(x,p.x),b=bracket(y,p.y);
    auto get=[&](double u,double v) {
        auto it=keys.find({u,v});if(it!=keys.end()) return it->second;
        if(missing) *missing=true;double d=std::numeric_limits<double>::infinity();V2 result(0);
        for(auto& kv:keys) {
            double dd=std::hypot(kv.first.first-u,kv.first.second-v);
            if(dd<d) {d=dd;result=kv.second;} // sorted map decides ties by x, then y
        }
        return result;
    };
    V2 c0=glm::mix(get(a[0],b[0]),get(a[0],b[1]),b[2]);
    V2 c1=glm::mix(get(a[1],b[0]),get(a[1],b[1]),b[2]);
    return glm::mix(c0,c1,a[2]);
}
}
