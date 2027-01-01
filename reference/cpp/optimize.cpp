#include "optimize.hpp"
#include <algorithm>
#include <cmath>
#include <set>
#include <stdexcept>

namespace anim {
PalettePath Capabilities::choose(std::size_t bones) const {
    if(!bones) throw std::invalid_argument("empty palette");
    if(uniformVectors>=8 && bones<=std::size_t((uniformVectors-4)/4)) return PalettePath::Uniform;
    if(vertexTextures>0 && textureSize>=4 && bones<=std::size_t(textureSize)) return PalettePath::Texture;
    return PalettePath::CPU;
}
BakeClip::BakeClip(const Rig& rig,const Clip& clip,Time d,unsigned frames):duration(d) {
    if(!frames || d<frames || frames>1000000) throw std::invalid_argument("invalid bake size");
    PoseSampler sampler;
    for(unsigned i=0;i<=frames;++i) {
        Time t=(d/frames)*i+((d%frames)*i)/frames;
        poses.push_back(sampler.sample(rig,clip,t));
    }
}
Pose BakeClip::sample(Time local) const {
    auto count=poses.size()-1;
    double f=double(std::clamp(local,Time(0),duration))/duration*count;
    auto i=std::min(count-1,std::size_t(f));
    double u=f-i;
    auto pose=poses[i];
    for(std::size_t j=0;j<pose.size();++j) {
        auto& a=pose[j];auto& b=poses[i+1][j];
        a.t=glm::mix(a.t,b.t,u);
        a.s=glm::mix(a.s,b.s,u);
        a.r=glm::normalize(glm::slerp(a.r,b.r,u));
    }
    return pose;
}
PlaybackResult LodPlayer::advance(Time logical,const Rig& rig,const Clip& original,const BakeClip& bake,
                                  bool useBake,bool dynamicIK,Time interval) {
    if(interval<1 || time.map(bake.duration).loop!=1 || time.map(bake.duration).local!=0)
        throw std::invalid_argument("invalid LOD interval or bake duration");
    auto phase=time.map(logical).local;
    auto visual=phase/interval*interval;
    bool baked=useBake&&!dynamicIK;
    auto pose=baked?bake.sample(visual):sampler.sample(rig,original,visual);
    return {std::move(pose),events.advance(time,logical),phase,baked};
}
bool Error::fits(double p,double r) const {
    return local<=p && world<=p && degrees<=r;
}
namespace {
std::uint16_t encode(double u) {
    return std::uint16_t(std::llround(65535*std::clamp(u,0.,1.)));
}
Quantized pack(const Track& t) {
    Quantized q{t.times.front(),t.times.back()-t.times.front(),t.values[0],t.values[0]};
    for(auto v:t.values) {q.low=glm::min(q.low,v); q.high=glm::max(q.high,v);}
    for(std::size_t i=0;i<t.times.size();++i) {
        q.ticks.push_back(encode(double(t.times[i]-q.start)/q.span));
        std::array<std::uint16_t,4> v{};
        for(int j=0;j<4;++j) if(q.high[j]>q.low[j])
            v[j]=encode((t.values[i][j]-q.low[j])/(q.high[j]-q.low[j]));
        q.values.push_back(v);
    }
    return q;
}
double angle(Quat a,Quat b) {
    double d=std::abs(glm::dot(glm::normalize(a),glm::normalize(b)));
    return glm::degrees(2*std::acos(std::min(1.,d)));
}
struct Truth {Time t;Pose pose;std::vector<Mat> world;};
Error compare(const Rig& rig,const Clip& candidate,const std::vector<Truth>& truth,double p,double r) {
    Error error;
    PoseSampler sampler;
    for(auto& ref:truth) {
        auto pose=sampler.sample(rig,candidate,ref.t);
        auto world=rig.fk(pose);
        for(std::size_t i=0;i<pose.size();++i) {
            auto& a=ref.pose[i]; auto& b=pose[i];
            error.local=std::max({error.local,glm::distance(a.t,b.t),glm::distance(a.s,b.s)});
            error.world=std::max(error.world,glm::distance(V3(ref.world[i][3]),V3(world[i][3])));
            error.degrees=std::max(error.degrees,angle(a.r,b.r));
        }
        if(!error.fits(p,r)) break;
    }
    return error;
}
}
Track Quantized::decode(std::size_t node,Property property) const {
    Track result{node,property,Interpolation::Linear};
    for(std::size_t i=0;i<ticks.size();++i) {
        Time dt=span/65535*ticks[i]+((span%65535)*ticks[i]+32767)/65535;
        if(i && start+dt<=result.times.back()) throw std::invalid_argument("quantized time collision");
        result.times.push_back(start+dt);
        auto v=low;
        for(int j=0;j<4;++j) v[j]+=(high[j]-low[j])*(values.at(i)[j]/65535.);
        result.values.push_back(v);
    }
    return result;
}
std::size_t Quantized::bytes() const {return 2*sizeof(Time)+2*sizeof(V4)+ticks.size()*10;}
Optimized ClipOptimizer::compress(const Rig& rig,const Clip& original) const {
    if(!(position>=0 && rotation>=0)) throw std::invalid_argument("negative tolerance");
    std::set<Time> times;
    for(auto& tr:original.tracks) {
        if(tr.times.empty() || tr.times.size()!=tr.values.size() || tr.times.front()<0)
            throw std::invalid_argument("track length or time");
        for(std::size_t i=0;i<tr.times.size();++i) {
            times.insert(tr.times[i]);
            if(i) {
                auto a=tr.times[i-1],b=tr.times[i];
                if(a>=b) throw std::invalid_argument("non-increasing track");
                times.insert(a+(b-a)/2);
            }
        }
    }
    PoseSampler sampler;
    std::vector<Truth> truth;
    for(auto t:times) {
        auto pose=sampler.sample(rig,original,t);
        truth.push_back({t,pose,rig.fk(pose)});
    }
    Optimized out{original};
    ++out.clip.version;
    out.packed.resize(original.tracks.size());
    auto fits=[&](){return compare(rig,out.clip,truth,position,rotation).fits(position,rotation);};
    for(std::size_t k=0;k<out.clip.tracks.size();++k) {
        auto& tr=out.clip.tracks[k];
        if(tr.interpolation==Interpolation::Linear) {
            if(std::all_of(tr.values.begin(),tr.values.end(),[&](V4 v){return v==tr.values.front();})) {
                tr.times.resize(1);tr.values.resize(1);
            }
            for(std::size_t i=1;i+1<tr.times.size();) {
                auto prev=tr;
                tr.times.erase(tr.times.begin()+i);
                tr.values.erase(tr.values.begin()+i);
                if(!fits()) {tr=std::move(prev);++i;}
            }
        }
        auto bytes=tr.times.size()*sizeof(Time)+(tr.values.size()+tr.in.size()+tr.out.size())*sizeof(V4);
        if(tr.interpolation==Interpolation::Linear && tr.times.size()>1) {
            auto q=pack(tr);
            if(q.bytes()<bytes) {
                auto prev=tr;
                try {
                    tr=q.decode(tr.node,tr.property);
                    if(fits()) {bytes=q.bytes();out.packed[k]=std::move(q);}
                    else tr=std::move(prev);
                } catch(const std::invalid_argument&) {tr=std::move(prev);}
            }
        }
        out.bytes+=bytes;
    }
    out.error=compare(rig,out.clip,truth,position,rotation);
    if(!out.error.fits(position,rotation)) throw std::runtime_error("optimizer budget exceeded");
    return out;
}
}
