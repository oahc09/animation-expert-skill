#include "draw_packet.hpp"
#include "frame.hpp"
#include <json.hpp>
#include <iostream>
using namespace anim;
using J=nlohmann::json;
int main(int argc,char** argv) try{
 if(argc!=3)throw std::invalid_argument("atlas_packet_scene normal|mirror upright|cw");
 const bool mirror=std::string(argv[1])=="mirror",cw=std::string(argv[2])=="cw";
 if((!mirror&&std::string(argv[1])!="normal")||(!cw&&std::string(argv[2])!="upright"))throw std::invalid_argument("unsupported plate");
 // Original 9 x 7 logical canvas. Only a 6 x 4 trimmed source region is packed in a 16 x 16 page.
 const int w=cw?4:6,h=cw?6:4;Atlas atlas{3,4,w,h,9,7,1,2,{2,3},cw};
 auto plate=[&](double x,double y){
  auto vert=[&](double u,double v){
   Point q=atlas.local({3+u,4+v});double worldX=x+q.x*3,worldY=y+q.y*3;
   return DrawVertex{{mirror?32-worldX:worldX,worldY},{(3+u)/16.,(4+v)/16.},{.85,1.,.75,.8},{.10,.06,.04,0}};
  };
  auto a=vert(0,0),b=vert(w,0),c=vert(w,h),d=vert(0,h);return cw?std::vector<DrawTri>{{b,c,d},{b,d,a}}:std::vector<DrawTri>{{a,b,c},{a,c,d}};
 };
 std::vector<V2> poly{{2,3},{26,3},{26,11},{12,11},{12,24},{2,24}};
 if(mirror)for(auto& p:poly)p.x=32-p.x;
 DrawKey a{"A","dual-tint","over","xyuv2color",false,0},b=a;b.texture="B";
 PacketStream s;s.scope.begin(poly,"hidden");
 s.append("base",true,a,plate(6,8));s.append("veil",true,b,plate(10,9));s.append("rim",true,a,plate(12,12));
 s.append("hidden",false,a,{});s.append("badge",true,b,plate(18,21));
 J output=J::array();
 for(auto& packet:s.packets){
  J vs=J::array();for(auto& t:packet.triangles)for(auto& v:t)vs.push_back({v.xy.x,v.xy.y,v.uv.x,v.uv.y,v.light.r,v.light.g,v.light.b,v.light.a,v.dark.r,v.dark.g,v.dark.b,v.dark.a});
  output.push_back({{"texture",packet.key.texture},{"slots",packet.slots},{"data",vs}});
 }
 std::cout<<J{{"packets",output},{"batchReasons",s.reasons}}.dump();
}catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
