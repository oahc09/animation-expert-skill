#include "motion.hpp"
#include <algorithm>
#include <cmath>
#include <stdexcept>
#include <utility>

namespace anim {
namespace {
void valid(bool ok,const std::string& reason) {if(!ok) throw std::invalid_argument(reason);}
Quat unit(Quat q) {
    double n=glm::length(q);
    valid(n>1e-12 && std::isfinite(n),"invalid rotation");
    return q/n;
}
Quat aligned(Quat a,Quat q) {return glm::dot(a,q)<0?-q:q;}
std::vector<Quat> bases(const Rig& rig) {
    std::vector<Quat> world(rig.rest.size());
    for(auto i:rig.order) {
        auto parent=rig.parent.at(i);
        world[i]=unit((parent<0?Quat(1,0,0,0):world.at(parent))*rig.rest.at(i).r);
    }
    return world;
}
}
MixResult PoseMixer::mix(const Pose& rest,const std::vector<Layer>& layers,double threshold) {
    valid(threshold>0 && std::isfinite(threshold),"invalid threshold");
    MixResult result{rest,{}};
    for(auto& l:layers) {
        valid(l.pose.size()==rest.size() && (l.mask.empty()||l.mask.size()==rest.size()) &&
              (l.reference.empty()||l.reference.size()==rest.size()),"layer size");
        valid(l.weight>=0 && std::isfinite(l.weight),"layer weight");
    }
    for(std::size_t i=0;i<rest.size();++i) {
        auto& weights=result.weights.emplace_back(layers.size()+1,0.);
        double sum=0;
        for(std::size_t k=0;k<layers.size();++k) {
            auto& l=layers[k];
            double m=l.mask.empty()?1:l.mask[i];
            valid(m>=0 && m<=1,"mask range");
            weights[k]=m*l.weight;
            if(l.reference.empty()) sum+=weights[k];
        }
        valid(std::isfinite(sum),"weight overflow");
        weights.back()=std::max(0.,threshold-sum);
        sum+=weights.back();
        V3 t(0),s(0);
        Quat q(0,0,0,0);
        for(std::size_t k=0;k<=layers.size();++k) {
            if(k<layers.size() && !layers[k].reference.empty()) continue;
            if(!weights[k]) continue;
            auto& value=k==layers.size()?rest[i]:layers[k].pose[i];
            double w=weights[k]/=sum;
            t+=w*value.t;
            s+=w*value.s;
            q+=w*aligned(q,unit(value.r));
        }
        q=unit(q);
        for(std::size_t k=0;k<layers.size();++k) {
            auto& l=layers[k];
            if(l.reference.empty() || weights[k]==0) continue;
            auto& ref=l.reference[i];
            auto& v=l.pose[i];
            double w=weights[k];
            t+=w*(v.t-ref.t);
            s+=w*(v.s-ref.s);
            Quat identity(1,0,0,0);
            auto delta=aligned(identity,glm::inverse(unit(ref.r))*unit(v.r));
            q=unit(q*glm::slerp(identity,delta,w));
        }
        result.pose[i]={t,q,s};
        result.pose[i].matrix();
    }
    return result;
}

GraphRunner::GraphRunner(std::set<std::string> states,std::vector<Edge> rules,std::string initial,Sample fn)
    :edges(std::move(rules)),current(std::move(initial)),sample(std::move(fn)) {
    valid(states.count(current) && bool(sample),"invalid initial state or sampler");
    for(auto& e:edges) {
        valid(states.count(e.from)&&states.count(e.to),"unknown state "+e.from+" -> "+e.to);
        valid(e.open>=0 && e.open<=e.close && e.fade>=0,"invalid exit window or fade");
    }
    std::stable_sort(edges.begin(),edges.end(),[](auto& a,auto& b){return a.priority>b.priority;});
}
Pose GraphRunner::evaluate(Time now) const {
    auto dest=sample(current,now-entered);
    if(now-entered>=fade) return dest;
    double u=double(now-entered)/fade;
    return PoseMixer::mix(source,{{source,1-u,{},{}},{dest,u,{},{}}}).pose;
}
Pose GraphRunner::update(Time now,std::uint64_t sequence,std::set<std::string> triggers) {
    valid(now>=last,"graph time reversed");
    if(sequence<=consumed) triggers.clear();
    auto pose=evaluate(now);
    auto savedState=current;
    auto savedSource=source;
    auto savedEntered=entered,savedFade=fade;
    auto savedFlag=interruptible;
    auto before=trace.size();
    std::string path=current;
    while(interruptible || now-entered>=fade) {
        auto edge=std::find_if(edges.begin(),edges.end(),[&](auto& e) {
            return e.from==current && now-entered>=e.open && now-entered<=e.close &&
                   (e.trigger.empty() || triggers.count(e.trigger));
        });
        if(edge==edges.end()) break;
        if(trace.size()-before>=16) {
            current=savedState; source=std::move(savedSource); entered=savedEntered;
            fade=savedFade; interruptible=savedFlag; trace.resize(before);
            throw std::runtime_error("immediate transitions exceeded: "+path);
        }
        trace.push_back({now,current,edge->to,edge->trigger,edge->priority});
        path+=" -> "+edge->to;
        triggers.erase(edge->trigger);
        source=pose;
        current=edge->to;
        entered=now;
        fade=edge->fade;
        interruptible=edge->interruptible;
        if(fade>0) break;
        pose=evaluate(now);
    }
    consumed=std::max(consumed,sequence);
    last=now;
    return pose;
}

RootDelta RootDelta::operator*(const RootDelta& b) const {return {t+unit(r)*b.t,unit(r*b.r)};}
RootDelta RootDelta::inverse() const {
    auto inv=glm::inverse(unit(r));
    return {inv*(-t),inv};
}
RootDelta RootDelta::between(Time a,Time b,Time duration,const std::function<RootDelta(Time)>& local) {
    if(b<a) return between(b,a,duration,local).inverse();
    Timeline timeline(duration);
    auto start=timeline.map(a),end=timeline.map(b);
    auto count=std::uint64_t(end.loop)-std::uint64_t(start.loop);
    auto origin=local(0).inverse();
    auto cycle=origin*local(duration);
    RootDelta loops;
    for(;count;count>>=1) {
        if(count&1) loops=loops*cycle;
        if(count>1) cycle=cycle*cycle;
    }
    return (origin*local(start.local)).inverse()*loops*origin*local(end.local);
}
void RootDelta::strip(TRS& root,const TRS& rest) {root.t=rest.t;root.r=rest.r;}

RetargetMap::RetargetMap(const Rig& src,const Rig& dst,const std::string& hip,
                         const std::string& knee,const std::string& ankle)
    :original(src.rest),base(dst.rest) {
    auto index=[](const Rig& rig,const std::string& name) {
        auto it=std::find(rig.ids.begin(),rig.ids.end(),name);
        valid(it!=rig.ids.end(),"missing joint "+name);
        return std::size_t(it-rig.ids.begin());
    };
    auto length=[&](const Rig& rig,std::size_t h) {
        auto k=index(rig,knee),a=index(rig,ankle);
        int joint=rig.parent.at(k);
        valid(joint>=0 && (joint==int(h) || rig.parent.at(joint)==int(h)) &&
              rig.parent.at(a)==int(k),"invalid leg hierarchy");
        auto w=rig.fk(rig.rest);
        double upper=glm::distance(V3(w[joint][3]),V3(w[k][3]));
        double lower=glm::distance(V3(w[k][3]),V3(w[a][3]));
        valid(upper>1e-9 && lower>1e-9,"zero leg length");
        return upper+lower;
    };
    hipSrc=index(src,hip);
    hipDst=index(dst,hip);
    ratio=length(dst,hipDst)/length(src,hipSrc);
    auto from=bases(src),to=bases(dst);
    for(std::size_t i=0;i<dst.ids.size();++i) {
        auto it=std::find(src.ids.begin(),src.ids.end(),dst.ids[i]);
        if(it==src.ids.end()) continue;
        auto j=std::size_t(it-src.ids.begin());
        joints.push_back({j,i,glm::inverse(to[i])*from[j]});
    }
}
Pose RetargetMap::apply(const Pose& pose) const {
    valid(pose.size()==original.size(),"source pose size");
    auto result=base;
    for(auto& j:joints) {
        auto delta=glm::inverse(unit(original[j.src].r))*unit(pose[j.src].r);
        result[j.dst].r=unit(base[j.dst].r*j.basis*delta*glm::inverse(j.basis));
    }
    result[hipDst].t+=ratio*(pose[hipSrc].t-original[hipSrc].t);
    return result;
}
}
