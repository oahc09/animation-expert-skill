#pragma once
#include "time.hpp"
#include <map>
#include <set>
#include <string>
#include <optional>
namespace anim {
enum class ChildClock { ParentAction, ParentTime, Independent };
struct ChildSlot {std::string name,child;};
struct ChildInstance {
    std::string id,action; std::vector<ChildSlot> slots;double alpha=1;
    Time local=0;std::uint64_t advances=0;std::optional<std::uint64_t> lastTick;
    ChildClock mode=ChildClock::ParentTime;
};
struct ChildDraw {std::string instancePath,slot;double alpha=1;};
class ChildArmatureHost {
    std::map<std::string,ChildInstance> nodes;
    std::map<std::string,std::string> owner;
    std::size_t limitDepth,limitSlots;
    std::vector<ChildDraw> flatten(const std::string&,std::set<std::string>&,const std::string&,double,std::size_t) const;
    void visit(const std::string&,const std::string&,std::uint64_t,Time,const ChildInstance*);
public:
    std::vector<std::string> events;
    explicit ChildArmatureHost(std::size_t depth=16,std::size_t slots=4096):limitDepth(depth),limitSlots(slots){}
    void add(std::string id,std::string action,double alpha,std::vector<std::string> slots);
    void attach(const std::string& parent,const std::string& slot,const std::string& child,ChildClock mode);
    void detach(const std::string& parent,const std::string& slot);
    void tick(const std::string& root,std::uint64_t epoch,Time local,Time elapsed,std::string action);
    void manual(const std::string& attached,std::uint64_t epoch,Time elapsed);
    std::vector<ChildDraw> draw(const std::string& root)const;
    const ChildInstance& get(const std::string& id)const{return nodes.at(id);}
    std::size_t attached()const{return owner.size();}
};
}
