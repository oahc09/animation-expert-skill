#include "child_armature.hpp"
#include <iostream>
#include <stdexcept>
#include <cmath>
using namespace anim;
#define CHECK(x) do{if(!(x))throw std::runtime_error(#x);}while(false)
int main(){
    ChildArmatureHost h(3,6);h.add("sheep","idle",.5,{"back","prop","face"});h.add("scarf","flow",.4,{"knot","badge"});h.add("star","shine",.8,{"star"});
    h.attach("sheep","prop","scarf",ChildClock::ParentTime);h.attach("scarf","badge","star",ChildClock::Independent);
    auto draw=h.draw("sheep");CHECK(draw.size()==4&&draw[0].slot=="back"&&draw[1].slot=="knot"&&draw[2].slot=="star"&&draw[3].slot=="face");
    CHECK(std::abs(draw[1].alpha-.2)<1e-10&&std::abs(draw[2].alpha-.16)<1e-10);
    try{h.attach("star","star","sheep",ChildClock::Independent);CHECK(false);}catch(const std::invalid_argument& e){CHECK(std::string(e.what()).find("star/scarf/sheep/star")!=std::string::npos);}
    for(int i=1;i<=120;++i){Time parent=i<=60?i*1000:60000;h.tick("sheep",i,parent,1000,"tap");h.manual("star",i,1000);h.manual("scarf",i,1000);}
    CHECK(h.get("scarf").local==60000&&h.get("star").local==120000&&h.get("scarf").action=="flow");
    CHECK(h.get("sheep").advances==120&&h.get("scarf").advances==120&&h.get("star").advances==120);
    CHECK(h.events.size()==3&&h.events[2]=="sheep/scarf/star:shine:120000");
    h.attach("sheep","prop","scarf",ChildClock::ParentAction);h.tick("sheep",121,3000,1000,"resume");
    CHECK(h.get("scarf").local==3000&&h.get("scarf").action=="resume"&&h.get("star").local==121000);
    h.add("long","long",1,{"a","b","c","d","e"});
    try{h.attach("sheep","prop","long",ChildClock::Independent);CHECK(false);}catch(const std::length_error&){}
    CHECK(h.get("sheep").slots[1].child=="scarf"&&h.attached()==2);
    for(int n=0;n<100;++n){h.detach("scarf","badge");CHECK(h.attached()==1);
        try{h.manual("star",122+n,1000);CHECK(false);}catch(const std::invalid_argument&){}
        h.attach("scarf","badge","star",ChildClock::Independent);CHECK(h.attached()==2);}
    h.detach("sheep","prop");h.detach("scarf","badge");CHECK(h.attached()==0);
    std::cout<<"3-level clock: 120 unique ticks per child; 0.5×0.4=0.2; independently clocked prop crossed host pause. 100 detach/attach cycles.\n";
}
