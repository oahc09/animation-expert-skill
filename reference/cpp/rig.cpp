#include "rig.hpp"
#include <glm/gtc/matrix_transform.hpp>
#include <algorithm>
#include <cmath>
#include <functional>
#include <stdexcept>
#include <unordered_set>

namespace anim {
static bool finite3(V3 p) {return std::isfinite(p.x)&&std::isfinite(p.y)&&std::isfinite(p.z);}
static void require(bool ok,const std::string& reason) {
    if(!ok) throw std::invalid_argument(reason);
}
Mat TRS::matrix() const {
    auto len=glm::length(r);
    require(finite3(t)&&finite3(s)&&std::isfinite(len)&&len>1e-12,"invalid TRS");
    return glm::translate(Mat(1),t)*glm::mat4_cast(r/len)*glm::scale(Mat(1),s);
}
Order sortDependencies(const std::vector<std::string>& ids,const Dependencies& deps) {
    require(ids.size()==deps.size(),"dependency size");
    std::unordered_set<std::string> unique;
    for(auto& id:ids) require(!id.empty() && unique.insert(id).second,"duplicate/empty id "+id);
    Order stack,result;
    std::vector<int> state(ids.size());
    std::function<void(std::size_t)> visit=[&](std::size_t n) {
        require(n<ids.size(),"dependency out of range");
        if(state[n]==2) return;
        if(state[n]==1) {
            std::string chain;
            for(auto it=std::find(stack.begin(),stack.end(),n);it!=stack.end();++it)
                chain+=ids[*it]+" -> ";
            throw std::invalid_argument("cycle: "+chain+ids[n]);
        }
        state[n]=1;
        stack.push_back(n);
        for(auto before:deps[n]) visit(before);
        stack.pop_back();
        state[n]=2;
        result.push_back(n);
    };
    for(std::size_t i=0;i<ids.size();++i) visit(i);
    return result;
}
void Rig::prepare() {
    require(parent.size()==ids.size() && rest.size()==ids.size(),"rig shape");
    Dependencies deps(ids.size());
    for(std::size_t i=0;i<parent.size();++i) {
        require(parent[i]>=-1,"negative parent");
        if(parent[i]>=0) deps[i].push_back(parent[i]);
    }
    order=sortDependencies(ids,deps);
}
std::vector<Mat> Rig::fk(const Pose& pose) const {
    require(order.size()==ids.size() && pose.size()==ids.size(),"pose shape");
    std::vector<Mat> world(ids.size());
    for(auto i:order) world[i]=(parent[i]<0?Mat(1):world.at(parent[i]))*pose[i].matrix();
    return world;
}
void SlotResolver::change(const std::string& id,const std::string& attachment) {
    for(auto& slot:slots) if(slot.id==id) {slot.attachment=attachment;return;}
    throw std::invalid_argument("missing slot "+id);
}
std::vector<Slot> SlotResolver::draw() const {
    std::vector<Slot> list;
    for(auto& s:slots) if(s.visible && !s.attachment.empty()) list.push_back(s);
    return list;
}
V2 Mesh2D::vertex(const std::vector<Mat>& world,std::size_t slot,V2 bind,
                  std::optional<V2> replacement,const std::vector<LocalInfluence>& weights) {
    if(weights.empty()) return V2(world.at(slot)*V4(replacement.value_or(bind),0,1));
    require(!replacement,"weighted vertices require local offsets");
    V2 point(0);
    double sum=0;
    for(auto& w:weights) {
        require(w.weight>=0 && std::isfinite(w.weight),"invalid weight");
        point+=w.weight*V2(world.at(w.bone)*V4(w.point+w.offset,0,1));
        sum+=w.weight;
    }
    require(sum>0 && std::isfinite(sum) && finite3(V3(point,0)),"invalid weighted vertex");
    return point/sum;
}
static void invertible(Mat m) {
    double det=glm::determinant(m);
    require(std::isfinite(det)&&std::abs(det)>1e-12,"singular transform");
}
std::vector<Mat> SkinCPU::palette(const Skin& skin,const std::vector<Mat>& world,Mat mesh) {
    require(skin.joints.size()==skin.inverseBind.size(),"inverse bind count");
    invertible(mesh);
    Mat inv=glm::inverse(mesh);
    std::vector<Mat> result;
    for(std::size_t i=0;i<skin.joints.size();++i)
        result.push_back(inv*world.at(skin.joints[i])*skin.inverseBind[i]);
    return result;
}
SkinResult SkinCPU::vertex(V3 p,const std::vector<Mat>& palette,
                           std::vector<Influence> weights,double budget) {
    require(finite3(p)&&budget>=0 && std::isfinite(budget),"invalid vertex or budget");
    for(auto w:weights) {
        require(w.joint<palette.size(),"joint index");
        require(std::isfinite(w.weight)&&w.weight>=0,"invalid weight");
    }
    auto blend=[&](std::size_t count) {
        double sum=0;
        V3 value(0);
        for(std::size_t i=0;i<count;++i) {
            auto w=weights[i];
            sum+=w.weight;
            value+=w.weight*V3(palette[w.joint]*V4(p,1));
        }
        require(sum>0 && std::isfinite(sum),"zero or overflowing weight sum");
        require(finite3(value/sum),"nonfinite vertex");
        return value/sum;
    };
    V3 full=blend(weights.size());
    if(weights.size()<=4) return {full,full,0,false};
    std::stable_sort(weights.begin(),weights.end(),[](auto a,auto b){return a.weight>b.weight;});
    V3 reduced=blend(4);
    double error=glm::distance(full,reduced);
    return {full,error>budget?full:reduced,error,error>budget};
}
V3 SkinCPU::normal(Mat m,V3 n) {
    invertible(m);
    auto v=glm::transpose(glm::inverse(glm::dmat3(m)))*n;
    require(finite3(v)&&glm::length(v)>1e-12,"invalid normal");
    return glm::normalize(v);
}
Solution TwoBoneIK::solve(V3 root,V3 target,V3 pole,double a,double b) {
    require(finite3(root)&&finite3(target)&&finite3(pole)&&a>1e-10&&b>1e-10&&
            std::isfinite(a*a+b*b),"invalid IK inputs or zero length");
    const double distance=glm::length(target-root);
    require(std::isfinite(distance),"invalid target");
    const V3 axis=distance>1e-10?(target-root)/distance:lastAxis;
    const double d=std::clamp(distance,std::abs(a-b),a+b);
    auto project=[&](V3 v){return v-axis*glm::dot(axis,v);};
    const double poleLength=glm::length(pole);
    require(std::isfinite(poleLength),"invalid pole");
    const V3 direction=poleLength>1e-10?pole/poleLength:V3(0);
    V3 bend=project(direction);
    bool collinear=glm::length(bend)<1e-8;
    if(collinear) bend=project(lastBend);
    if(glm::length(bend)<1e-8) bend=project(std::abs(axis.y)<.9?V3(0,1,0):V3(1,0,0));
    bend=glm::normalize(bend);
    // Keep the continuous branch across a pole crossing. A deliberately
    // reversed pole starts a new branch.
    if(glm::dot(lastPole,direction)>.99 && glm::dot(lastAxis,axis)>.99 &&
       glm::dot(lastBend,bend)<0) bend=-bend;
    const double x=d>0?std::clamp((a*a-b*b+d*d)/(2*d),-a,a):0;
    const double y=std::sqrt(std::max(0.,a*a-x*x));
    const double angle=std::acos(std::clamp((a*a+b*b-d*d)/(2*a*b),-1.,1.));
    V3 end=root+d*axis;
    require(finite3(end)&&finite3(bend)&&std::isfinite(angle),"nonfinite IK result");
    lastBend=bend;
    lastAxis=axis;
    lastPole=direction;
    return {root+x*axis+y*bend,end,angle,glm::distance(target,end),
            collinear || distance<=1e-10 || y<=1e-10};
}
Solution TwoBoneIK::apply(const Rig& rig,Pose& pose,std::size_t tip,V3 target,V3 pole) {
    int middle=rig.parent.at(tip);
    require(middle>=0 && rig.parent.at(middle)>=0,"IK needs two parents");
    int root=rig.parent[middle];
    for(int i=int(tip);i>=0;i=rig.parent[i])
        require(glm::length(pose.at(i).s-V3(1))<1e-10,"IK requires unit scales");
    auto world=rig.fk(pose);
    auto pos=[&](int i){return V3(world.at(i)[3]);};
    auto s=solve(pos(root),target,pole,glm::length(pose[middle].t),glm::length(pose[tip].t));
    auto aim=[&](int i,int child,V3 goal) {
        auto q=rig.parent[i]<0?Quat(1,0,0,0):glm::quat_cast(world[rig.parent[i]]);
        auto from=glm::normalize(pos(child)-pos(i)),to=glm::normalize(goal-pos(i));
        pose[i].r=glm::normalize(glm::inverse(q)*Quat(from,to)*q*pose[i].r);
        world=rig.fk(pose);
    };
    aim(root,middle,s.joint);
    aim(middle,int(tip),s.end);
    return s;
}
}
