#include "child_armature.hpp"
#include <cmath>
#include <algorithm>
#include <stdexcept>
#include <limits>
namespace anim {
void ChildArmatureHost::add(std::string id,std::string action,double alpha,std::vector<std::string> slots){
    if(id.empty()||id.find('/')!=std::string::npos||nodes.count(id)||!std::isfinite(alpha)||alpha<0||alpha>1)
        throw std::invalid_argument("invalid child ID or opacity");
    ChildInstance n;n.id=id;n.action=std::move(action);n.alpha=alpha;std::set<std::string> seen;
    for(auto s:slots){
        if(s.empty()||s.find('/')!=std::string::npos||!seen.insert(s).second)throw std::invalid_argument("invalid child slot");
        n.slots.push_back({s,{}});
    }
    if(slots.size()>limitSlots)throw std::length_error("slot budget");
    nodes.emplace(id,std::move(n));
}
void ChildArmatureHost::attach(const std::string& parent,const std::string& slot,const std::string& child,ChildClock mode){
    auto& n=nodes.at(parent);auto& b=nodes.at(child);auto it=std::find_if(n.slots.begin(),n.slots.end(),[&](const auto& s){return s.name==slot;});
    if(it==n.slots.end())throw std::invalid_argument("missing child slot");
    if(it->child==child){b.mode=mode;return;}
    if(owner.count(child))throw std::invalid_argument("child already owns a clock");
    std::string ancestor=parent,path=parent;
    while(true){
        if(ancestor==child)throw std::invalid_argument("child clock cycle: "+path+"/"+parent);
        auto par=owner.find(ancestor);if(par==owner.end())break;ancestor=par->second;path+="/"+ancestor;
    }
    auto old=it->child;auto prevMode=b.mode;
    it->child=child;owner[child]=parent;if(!old.empty())owner.erase(old);b.mode=mode;
    try{draw(ancestor);}catch(...){it->child=old;owner.erase(child);if(!old.empty())owner[old]=parent;b.mode=prevMode;throw;}
}
void ChildArmatureHost::detach(const std::string& parent,const std::string& slot){
    for(auto& s:nodes.at(parent).slots)if(s.name==slot){if(!s.child.empty())owner.erase(s.child);s.child.clear();return;}
    throw std::invalid_argument("missing child slot");
}
std::vector<ChildDraw> ChildArmatureHost::flatten(const std::string& id,std::set<std::string>& active,const std::string& path,double alpha,std::size_t depth)const{
    if(depth>limitDepth)throw std::length_error("child depth limit: "+path);
    if(!active.insert(id).second)throw std::invalid_argument("child draw cycle: "+path);
    std::vector<ChildDraw> out;auto& n=nodes.at(id);double opacity=n.alpha*alpha;
    for(auto& s:n.slots){
        if(s.child.empty())out.push_back({path,s.name,opacity});
        else{auto nested=flatten(s.child,active,path+"/"+s.child,opacity,depth+1);
             out.insert(out.end(),nested.begin(),nested.end());}
        if(out.size()>limitSlots)throw std::length_error("expanded slot budget");
    }
    active.erase(id);return out;
}
std::vector<ChildDraw> ChildArmatureHost::draw(const std::string& root)const{
    std::set<std::string> active;return flatten(root,active,root,1,1);
}
void ChildArmatureHost::visit(const std::string& id,const std::string& path,std::uint64_t tick,Time dt,const ChildInstance* parent){
    auto& n=nodes.at(id);
    if(n.lastTick){
        if(*n.lastTick==tick)return;
        if(*n.lastTick>tick)throw std::invalid_argument("child tick moved backwards");
    }
    if(parent){
        if(n.mode==ChildClock::Independent){
            if(dt>0 && n.local>std::numeric_limits<Time>::max()-dt)throw std::overflow_error("child clock overflow");
            n.local+=dt;
        }else{n.local=parent->local;if(n.mode==ChildClock::ParentAction)n.action=parent->action;}
    }
    n.lastTick=tick;++n.advances;events.push_back(path+":"+n.action+":"+std::to_string(n.local));
    for(auto& s:n.slots)if(!s.child.empty())visit(s.child,path+"/"+s.child,tick,dt,&n);
}
void ChildArmatureHost::tick(const std::string& root,std::uint64_t epoch,Time local,Time dt,std::string action){
    if(owner.count(root)||dt<0)throw std::invalid_argument("not a root or negative elapsed");
    auto& n=nodes.at(root);if(n.lastTick&&epoch<=*n.lastTick){
        if(epoch==*n.lastTick)return;
        throw std::invalid_argument("root tick moved backwards");
    }
    events.clear();n.local=local;n.action=std::move(action);visit(root,root,epoch,dt,nullptr);
}
void ChildArmatureHost::manual(const std::string& id,std::uint64_t epoch,Time dt){
    auto& n=nodes.at(id);if(!owner.count(id)||dt<0)throw std::invalid_argument("no attached clock");
    if(n.lastTick&&epoch==*n.lastTick)return;
    // The owner dispatches the only authoritative tick to avoid accidentally using yesterday's parent time.
    throw std::invalid_argument("child frame requires current owner tick");
}
}
