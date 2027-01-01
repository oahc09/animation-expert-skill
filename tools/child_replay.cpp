#include "child_armature.hpp"
#include <json.hpp>
#include <iostream>
#include <stdexcept>
using namespace anim;
using Json=nlohmann::json;
int main() try {
    ChildArmatureHost h(3,6);
    h.add("lamb","idle",.5,{"body","scarf-slot","face"});h.add("scarf","rest",.4,{"cloth","charm-slot"});
    h.add("star","twirl",.8,{"pendant"});h.add("moon","sway",.8,{"pendant"});
    h.attach("lamb","scarf-slot","scarf",ChildClock::ParentAction);
    std::string active="star";h.attach("scarf","charm-slot",active,ChildClock::Independent);
    Json rows=Json::array();unsigned detachedRejects=0;std::string cycle;
    for(unsigned i=1;i<=130;i++){
        if(i>=21&&i<=120){
            auto old=active;active=old=="star"?"moon":"star";
            h.attach("scarf","charm-slot",active,ChildClock::Independent);
            try{h.manual(old,i,16667);throw std::logic_error("old pendant clock was accepted");}
            catch(const std::invalid_argument&){detachedRejects++;}
        }
        const Time parent=std::min(i,4u)*16667;
        h.tick("lamb",i,parent,16667,"hold");h.manual(active,i,16667);
        auto draw=h.draw("lamb");Json list=Json::array();
        for(const auto& d:draw)list.push_back({{"path",d.instancePath},{"slot",d.slot},{"opacity",d.alpha}});
        rows.push_back({{"tick",i},{"root",h.get("lamb").local},{"scarf",h.get("scarf").local},{"child",h.get(active).local},{"active",active},{"draw",list},{"events",h.events},{"owners",h.attached()}});
    }
    try{h.attach(active,"pendant","lamb",ChildClock::Independent);}catch(const std::invalid_argument& e){cycle=e.what();}
    h.detach("scarf","charm-slot");h.detach("lamb","scarf-slot");
    Json out={{"rows",rows},{"rejectedOld",detachedRejects},{"remainingOwners",h.attached()},{"cycle",cycle},{"rootTicks",h.get("lamb").advances},{"scarfTicks",h.get("scarf").advances},{"pendantTicks",h.get("star").advances+h.get("moon").advances}};
    std::cout<<out.dump()<<'\n';return 0;
} catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
