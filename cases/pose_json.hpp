#pragma once
#include "rig.hpp"
#include <json.hpp>

namespace pose_json {
using namespace anim;
using Json=nlohmann::json;
inline Json xyz(V3 p){return {p.x,p.y,p.z};}
inline Json joint(Mat m) {
    Quat q=glm::normalize(glm::quat_cast(m));
    return {{"p",xyz(V3(m[3]))},{"q",{q.x,q.y,q.z,q.w}}};
}
inline void addBones(Json& f,const Rig& rig,const std::vector<Mat>& world,const std::string& prefix="") {
    for(auto i:rig.order) f["joints"][prefix+rig.ids[i]]=joint(world[i]);
}
}
