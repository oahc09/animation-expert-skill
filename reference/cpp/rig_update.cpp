#include "rig.hpp"
#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace anim {
using K=UpdateOp2D::Kind;

UpdatePlan2D UpdatePlan2D::compile(const Rig& rig,const std::vector<WorldPin2D>& ordered) {
    // Bone identity is separate from an operation output. e.g. arm@rest and arm@pin
    // are different values; descendants must use the latter AFTER that particular pin.
    if(rig.order.size()!=rig.ids.size()) throw std::invalid_argument("rig not prepared");
    UpdatePlan2D p;
    p.outputs.resize(rig.ids.size());
    auto write=[&](K k,const std::string& id,std::size_t bone,Order reads,double mix=0.) {
        auto index=p.ops.size();
        for(auto in:reads) if(in>=index) throw std::invalid_argument("non-topological read "+id);
        p.ops.push_back({k,id,bone,std::move(reads),mix});return index;
    };
    for(std::size_t b=0;b<rig.ids.size();++b) write(K::Local,rig.ids[b]+"@local",b,{});
    auto compose=[&](std::size_t b,const std::string& stage) {
        Order reads{b};
        if(rig.parent[b]>=0) reads.push_back(p.outputs.at(rig.parent[b]));
        p.outputs[b]=write(K::Compose,rig.ids[b]+"@"+stage,b,std::move(reads));
    };
    for(auto b:rig.order) compose(b,"setup");
    for(auto& pin:ordered) {
        if(pin.bone>=rig.ids.size()||pin.target>=rig.ids.size()||!std::isfinite(pin.mix)||pin.mix<0||pin.mix>1)
            throw std::invalid_argument("invalid world-translation "+pin.id);
        // Reading an unconstrained descendant as a target for its own ancestor is feedback,
        // not one converged evaluation. Name the path rather than iterate a fixed number of times.
        if(pin.mode==WorldPin2D::Mode::QuadraticParameter && (pin.controls.size()!=2||!std::isfinite(pin.parameter)||pin.parameter<0||pin.parameter>1))
            throw std::invalid_argument("invalid quadratic path "+pin.id);
        Order targets{pin.target};targets.insert(targets.end(),pin.controls.begin(),pin.controls.end());
        for(auto target:targets){if(target>=rig.ids.size())throw std::invalid_argument("invalid target "+pin.id);
        std::string chain;
        for(int n=int(target);n>=0;n=rig.parent[n]) {
            chain+=rig.ids[n]+" -> ";
            if(n==int(pin.bone)) throw std::invalid_argument("cycle: "+pin.id+" -> "+chain+pin.id);
        }
        }
        Order inputs{p.outputs[pin.bone]};for(auto target:targets)inputs.push_back(p.outputs[target]);
        const auto kind=pin.mode==WorldPin2D::Mode::Aim?K::Aim:pin.mode==WorldPin2D::Mode::QuadraticParameter?K::Quadratic:K::Pin;
        p.outputs[pin.bone]=write(kind,rig.ids[pin.bone]+"@"+pin.id,pin.bone,std::move(inputs),pin.mix);
        p.ops.back().parameter=pin.parameter;
        std::vector<bool> touched(rig.ids.size(),false);touched[pin.bone]=true;
        for(auto b:rig.order) {
            if(rig.parent[b]>=0 && touched[rig.parent[b]]) {compose(b,pin.id);touched[b]=true;}
        }
    }
    return p;
}

std::vector<Mat> UpdateState2D::evaluate(const UpdatePlan2D& plan,const Pose& pose,bool force) {
    if(pose.size()!=plan.outputs.size()) throw std::invalid_argument("pose shape");
    std::vector<Mat> local;local.reserve(pose.size());
    for(auto& x:pose) local.push_back(x.matrix()); // reject invalid input before mutation
    bool reset=lastPlan!=&plan || values.size()!=plan.ops.size();
    if(reset) {values.assign(plan.ops.size(),Mat(1));revisions.assign(plan.ops.size(),0);lastPlan=&plan;}
    trace.clear();
    std::vector<bool> changed(plan.ops.size(),false);
    for(std::size_t i=0;i<plan.ops.size();++i) {
        const auto& op=plan.ops[i];std::vector<std::string> causes;
        if(reset || force) causes.push_back(reset?"initial":"forced");
        if(op.kind==K::Local && local[op.bone]!=values[i]) causes.push_back(op.id);
        for(auto r:op.read) if(changed[r]) causes.push_back(plan.ops[r].id);
        if(causes.empty()) continue;
        Mat result(1);
        if(op.kind==K::Local) result=local[op.bone];
        else if(op.kind==K::Compose) result=(op.read.size()==1?Mat(1):values[op.read[1]])*values[op.read[0]];
        else {
            result=values[op.read[0]];
            const auto a=result[3];auto b=values[op.read[1]][3];
            if(op.kind==K::Aim){
                const auto d=V2(b-a),basis=V2(result[0]);
                if(glm::length(d)>1e-12 && glm::length(basis)>1e-12) {
                    const double theta=std::atan2(basis.x*d.y-basis.y*d.x,glm::dot(basis,d))*op.mix, c=std::cos(theta),s=std::sin(theta);
                    for(int j=0;j<2;++j){auto v=V2(result[j]);result[j].x=c*v.x-s*v.y;result[j].y=s*v.x+c*v.y;}
                }
            }else{
                if(op.kind==K::Quadratic){double t=op.parameter,v=1.-t;
                    b=b*v*v+values[op.read[2]][3]*(2*v*t)+values[op.read[3]][3]*(t*t);}
                result[3].x=a.x+(b.x-a.x)*op.mix;result[3].y=a.y+(b.y-a.y)*op.mix;
            }
        }
        changed[i]=reset || values[i]!=result;
        if(changed[i]) {values[i]=result;++revisions[i];}
        trace.push_back({op.id,std::move(causes)});
    }
    std::vector<Mat> out;out.reserve(plan.outputs.size());
    for(auto i:plan.outputs) out.push_back(values[i]);
    return out;
}
}
