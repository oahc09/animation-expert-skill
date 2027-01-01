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
Quantized pack(const Track& t,bool smallestThree) {
    Quantized q{t.times.front(),t.times.back()-t.times.front(),t.values[0],t.values[0]};
    for(auto v:t.values) {q.low=glm::min(q.low,v); q.high=glm::max(q.high,v);}
    for(std::size_t i=0;i<t.times.size();++i) {
        q.ticks.push_back(encode(double(t.times[i]-q.start)/q.span));
        if(smallestThree && t.property==Property::Rotation) {
            V4 v=t.values[i];double n=glm::length(v);
            if(!(std::isfinite(n)&&n>1e-12)) throw std::invalid_argument("invalid rotation key");
            v/=n;int pivot=0;
            for(int k=1;k<4;++k) if(std::abs(v[k])>std::abs(v[pivot])) pivot=k;
            if(v[pivot]<0.) v=-v;
            q.rotations.push_back(static_cast<std::uint8_t>(pivot));
            for(int k=0;k<4;++k) if(k!=pivot) {
                auto bits=encode(.5+v[k]/std::sqrt(2.));
                q.rotations.push_back(static_cast<std::uint8_t>(bits));
                q.rotations.push_back(static_cast<std::uint8_t>(bits>>8));
            }
            continue;
        }
        std::array<std::uint16_t,4> v{};
        for(int j=0;j<4;++j) if(q.high[j]>q.low[j])
            v[j]=encode((t.values[i][j]-q.low[j])/(q.high[j]-q.low[j]));
        q.values.push_back(v);
    }
    return q;
}
double angle(Quat a,Quat b) {
    a=glm::normalize(a);b=glm::normalize(b);
    if(glm::dot(a,b)<0.) b=-b;
    // Half-angle chord remains well conditioned at zero. Identical originals must
    // have exactly zero error when a zero-budget attempt falls back to raw data.
    return glm::degrees(4*std::asin(std::min(1.,glm::length(a-b)*.5)));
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
    if(!rotations.empty() && (property!=Property::Rotation || rotations.size()%7
        || rotations.size()/7!=ticks.size() || !values.empty())) throw std::invalid_argument("rotation payload layout");
    for(std::size_t i=0;i<ticks.size();++i) {
        Time dt=span/65535*ticks[i]+((span%65535)*ticks[i]+32767)/65535;
        if(i && start+dt<=result.times.back()) throw std::invalid_argument("quantized time collision");
        result.times.push_back(start+dt);
        if(!rotations.empty()) {
            std::size_t k=7*i;auto pivot=rotations[k++];if(pivot>3) throw std::invalid_argument("rotation pivot");
            V4 v(0);double sum=0;
            for(int c=0;c<4;++c) if(c!=pivot) {
                auto bits=std::uint16_t(rotations[k])|(std::uint16_t(rotations[k+1])<<8);k+=2;
                v[c]=std::sqrt(2.)*(double(bits)/65535.-.5);sum+=v[c]*v[c];
            }
            if(sum>1.0001) throw std::invalid_argument("rotation payload norm");
            v[pivot]=std::sqrt(std::max(0.,1.-sum));v=glm::normalize(v);
            if(i && glm::dot(v,result.values.back())<0.) v=-v;
            result.values.push_back(v);continue;
        }
        auto v=low;
        for(int j=0;j<4;++j) v[j]+=(high[j]-low[j])*(values.at(i)[j]/65535.);
        result.values.push_back(v);
    }
    return result;
}
std::size_t Quantized::bytes() const {
    return !rotations.empty()?2*sizeof(Time)+2*ticks.size()+rotations.size():
                              2*sizeof(Time)+2*sizeof(V4)+ticks.size()*10;
}
Optimized ClipOptimizer::compress(const Rig& rig,const Clip& original) const {
    if(!(std::isfinite(position)&&std::isfinite(rotation)&&position>=0 && rotation>=0)) throw std::invalid_argument("negative tolerance");
    std::set<Time> times;
    for(auto& tr:original.tracks) {
        if(tr.times.empty() || tr.times.size()!=tr.values.size() || tr.times.front()<0)
            throw std::invalid_argument("track length or time");
        for(std::size_t i=0;i<tr.times.size();++i) {
            times.insert(tr.times[i]);
            if(i) {
                auto a=tr.times[i-1],b=tr.times[i];
                if(a>=b) throw std::invalid_argument("non-increasing track");
                // Check quarter points too: world-space extrema can be invisible at a
                // middle key for mixed parent/child rotations. This is a sampled gate,
                // not a mathematical continuous bound.
                auto delta=b-a;
                times.insert(a+delta/2);
                if(smallestThree) {times.insert(a+delta/4);times.insert(b-delta/4);}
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
    out.segmented.resize(original.tracks.size());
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
        if(adaptiveRotation && tr.property==Property::Rotation && tr.interpolation==Interpolation::Linear && tr.times.size()>1) {
            auto prev=tr;
            auto sr=SegmentedRotations::encode(prev,[&](const Track& candidate){tr=candidate;return fits();});
            tr=prev;
            if(sr && sr->data.size()<bytes) {
                tr=sr->decode(tr.node);bytes=sr->data.size();out.segmented[k]=std::move(sr);
            }
        }
        if(!out.segmented[k] && tr.interpolation==Interpolation::Linear && tr.times.size()>1) {
            auto q=pack(tr,smallestThree);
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
