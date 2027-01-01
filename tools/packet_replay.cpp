#include "draw_packet.hpp"
#include <json.hpp>
#include <iostream>
using namespace anim;
using Json=nlohmann::json;
// Original plate in 32×32 pixel coordinates. Opaque dead space above tests hidden end-slot lifecycle.
DrawVertex cv(double x,double y){return {{x,y},{(x+2)/40.,(y+2)/40.},{.8,1.,.7,.5},{.04,.03,.05,.0}};}
int main(int argc,char** argv){
    bool mirror=argc==2&&std::string(argv[1])=="mirror";
    auto vertex=[&](double x,double y){auto q=cv(x,y);if(mirror)q.xy.x=32-x;return q;};
    auto mask=std::vector<V2>{{2,2},{26,2},{26,10},{10,10},{10,24},{2,24}};
    if(mirror)for(auto& p:mask)p.x=32-p.x;
    auto quad=[&](double x0,double y0,double x1,double y1){
        auto a=vertex(x0,y0),b=vertex(x1,y0),c=vertex(x1,y1),d=vertex(x0,y1);
        return std::vector<DrawTri>{{a,b,c},{a,c,d}};
    };
    DrawKey a{"checker","skeleton","over","uv2color",true,0},b=a;b.texture="inverted";
    PacketStream stream;stream.scope.begin(mask,"hidden");
    stream.append("coat",true,a,quad(0,0,32,32));
    stream.append("veil",true,b,quad(5,3,24,22));
    stream.append("gloss",true,a,quad(7,4,22,22));
    stream.append("hidden",false,a,{});stream.append("badge",true,b,quad(16,16,24,22));
    Json out=Json::array();
    for(auto& packet:stream.packets){
        Json verts=Json::array();
        for(auto& t:packet.triangles)for(auto v:t)verts.push_back({v.xy.x,v.xy.y,v.uv.x,v.uv.y,v.light.r,v.light.g,v.light.b,v.light.a,v.dark.r,v.dark.g,v.dark.b,v.dark.a});
        out.push_back({{"texture",packet.key.texture},{"slots",packet.slots},{"verts",verts}});
    }
    std::cout<<out.dump();
}
