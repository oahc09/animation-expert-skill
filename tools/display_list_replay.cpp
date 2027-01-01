// Feed public converter packets to the real native draw/slot path; no external runtime linkage.
#include "rig.hpp"
#include <json.hpp>
#include <fstream>
#include <iostream>
using namespace anim;using Json=nlohmann::json;
int main(int argc,char** argv)try{
    if(argc!=2)throw std::invalid_argument("expected JSON packet series");
    std::ifstream input(argv[1]);if(!input)throw std::invalid_argument("missing packets");Json batches;input>>batches;
    Json result=Json::array();SlotResolver s;
    for(const auto& pack:batches){
      auto names=pack.at("setupOrder").get<std::vector<std::string>>();const auto& p=pack.at("runtimeSlotFrame");
      if(s.slots.empty()){for(auto& id:names)s.slots.push_back({id,"",0});s.rememberSetup();}
      else{if(names.size()!=s.slots.size())throw std::invalid_argument("slot count mismatch");
           for(std::size_t i=0;i<names.size();++i)if(names[i]!=s.slots[i].id)throw std::invalid_argument("setup changed");}
      SlotFrame k;k.attachments=p.at("attachments").get<std::map<std::string,std::string>>();
      for(const auto& it:k.attachments){if(!it.second.empty())s.registry.emplace(it.second,Attachment2D{it.second,it.second,it.second,"",0,true});}
      k.visibility=p.at("visibility").get<std::map<std::string,bool>>();k.drawOrder=p.at("drawOrder").get<Order>();s.apply(k);
      Json draw=Json::array();for(const auto& slot:s.draw())draw.push_back({{"slot",slot.id},{"attachment",slot.attachment}});
      result.push_back(draw);
    }
    std::cout<<result.dump()<<'\n';
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
