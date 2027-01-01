#include "rig.hpp"
#include <json.hpp>
#include <algorithm>
#include <stdexcept>

namespace anim {
using Json=nlohmann::json;
static std::size_t lookup(const std::vector<std::string>& ids,const std::string& id) {
    auto it=std::find(ids.begin(),ids.end(),id);
    if(it==ids.end()) throw std::invalid_argument("missing id "+id);
    return it-ids.begin();
}
Rig2D Rig2D::parse(const std::string& text) {
    auto doc=Json::parse(text);
    if(!doc.contains("version")) throw std::invalid_argument("missing rig.version");
    if(doc.at("version")!=1)
        throw std::invalid_argument("unsupported rig.version="+doc.at("version").dump().substr(0,64)+" expected 1");
    Rig2D result;
    auto& rig=result.bones;
    auto& bones=doc.at("bones");
    if(!bones.is_array() || bones.empty()) throw std::invalid_argument("missing bones");
    for(auto& bone:bones) rig.ids.push_back(bone.at("id"));
    for(auto& bone:bones) {
        rig.parent.push_back(bone.contains("parent")?int(lookup(rig.ids,bone.at("parent"))):-1);
        rig.rest.push_back({{bone.value("x",0.),bone.value("y",0.),0},
            glm::angleAxis(bone.value("angle",0.),V3(0,0,1)),
            {bone.value("sx",1.),bone.value("sy",1.),1}});
    }
    rig.prepare();
    std::vector<std::string> names;
    for(auto& slot:doc.at("slots")) {
        names.push_back(slot.at("id"));
        result.layers.slots.push_back({names.back(),slot.at("attachment"),
            lookup(rig.ids,slot.at("bone")),slot.value("visible",true)});
    }
    for(const auto& a:doc.value("attachments",Json::array())) {
        Attachment2D entry{a.at("id"),a.value("name",std::string{}),a.value("owner",std::string{}),
            a.value("topology",std::string{}),0,a.value("ready",true)};
        auto count=a.value("pointCount",std::int64_t(0));
        if(count<0 || (count>0 && (entry.owner.empty() || entry.topology.empty())))
            throw std::invalid_argument("incomplete mesh attachment "+entry.id);
        entry.pointCount=std::size_t(count);
        if(entry.id.empty() || !result.layers.registry.emplace(entry.id,entry).second)
            throw std::invalid_argument("duplicate/empty attachment "+entry.id);
    }
    result.layers.rememberSetup();
    sortDependencies(names,Dependencies(names.size()));
    names.clear();
    auto constraints=doc.value("constraints",Json::array());
    for(auto& c:constraints) names.push_back(c.at("id"));
    Dependencies deps(names.size());
    for(std::size_t i=0;i<names.size();++i)
        for(auto& id:constraints[i].value("after",std::vector<std::string>{}))
            deps[i].push_back(lookup(names,id));
    std::vector<WorldPin2D> pins;
    for(auto i:sortDependencies(names,deps)) {
        result.constraints.push_back(names[i]);
        auto& c=constraints[i];
        if(!c.contains("type")) continue; // legacy constraint-order-only records
        const auto type=c.at("type");
        if(type!="world-translation"&&type!="world-aim"&&type!="quadratic-at-t")throw std::invalid_argument("unknown 2D constraint type "+names[i]);
        WorldPin2D pin{names[i],lookup(rig.ids,c.at("bone")),lookup(rig.ids,c.at("target")),c.value("mix",1.)};
        if(type=="world-aim")pin.mode=WorldPin2D::Mode::Aim;
        if(type=="quadratic-at-t"){pin.mode=WorldPin2D::Mode::QuadraticParameter;pin.parameter=c.at("parameter");
            for(const auto& id:c.at("controls"))pin.controls.push_back(lookup(rig.ids,id));}
        pins.push_back(std::move(pin));
    }
    result.updatePlan=std::make_shared<const UpdatePlan2D>(UpdatePlan2D::compile(rig,pins));
    result.update(rig.rest);
    return result;
}
}
