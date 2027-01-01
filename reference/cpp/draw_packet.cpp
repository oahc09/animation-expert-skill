#include "draw_packet.hpp"
#include <algorithm>
#include <cmath>
#include <numeric>
#include <stdexcept>
namespace anim {
namespace {
double turn(V2 a,V2 b,V2 c){return (b.x-a.x)*(c.y-a.y)-(b.y-a.y)*(c.x-a.x);}
constexpr double eps=1e-10;
bool onOrIn(V2 p,V2 a,V2 b,V2 c){
    return turn(a,b,p)>=-eps&&turn(b,c,p)>=-eps&&turn(c,a,p)>=-eps;
}
bool crossEdges(V2 a,V2 b,V2 c,V2 d){
    auto on=[](V2 p,V2 q,V2 v){return std::abs(turn(p,q,v))<=eps&&glm::dot(v-p,v-q)<=eps;};
    return (turn(a,b,c)*turn(a,b,d)<-eps&&turn(c,d,a)*turn(c,d,b)<-eps)
        ||on(a,b,c)||on(a,b,d)||on(c,d,a)||on(c,d,b);
}
DrawVertex mix(DrawVertex a,DrawVertex b,double t){return {
    glm::mix(a.xy,b.xy,t),glm::mix(a.uv,b.uv,t),glm::mix(a.light,b.light,t),glm::mix(a.dark,b.dark,t)};}
std::string changed(const DrawKey& a,const DrawKey& b){
    if(a.texture!=b.texture)return "texture";
    if(a.material!=b.material)return "material";
    if(a.blend!=b.blend)return "blend";
    if(a.premultiplied!=b.premultiplied)return "alpha-mode";
    if(a.clipGeneration!=b.clipGeneration)return "clip-generation";
    if(a.vertexLayout!=b.vertexLayout)return "vertex-layout";
    return {};
}
}
bool ClipScope::begin(const std::vector<V2>& contour,std::string last){
    if(!pieces.empty())return false;
    if(last.empty())throw std::invalid_argument("clip requires end slot");
    std::vector<V2> p=contour;
    if(p.size()>1&&glm::length(p.front()-p.back())<eps)p.pop_back();
    if(p.size()<3)throw std::invalid_argument("need simple clip contour");
    for(std::size_t i=0;i<p.size();++i){
        if(!std::isfinite(p[i].x)||!std::isfinite(p[i].y)||glm::length(p[i]-p[(i+1)%p.size()])<eps)
            throw std::invalid_argument("nonfinite/duplicate clip vertex");
        for(std::size_t j=i+1;j<p.size();++j)
            if(j!=(i+1)%p.size()&&i!=(j+1)%p.size()&&crossEdges(p[i],p[(i+1)%p.size()],p[j],p[(j+1)%p.size()]))
                throw std::invalid_argument("non-simple clip contour");
    }
    double area=0;for(std::size_t i=1;i+1<p.size();++i)area+=turn(p[0],p[i],p[i+1]);
    if(std::abs(area)<eps)throw std::invalid_argument("zero clip area");
    if(area<0)std::reverse(p.begin(),p.end());
    std::vector<std::array<V2,3>> staged;std::vector<std::size_t> ids(p.size());std::iota(ids.begin(),ids.end(),0);
    while(ids.size()>3){
        bool taken=false;
        for(std::size_t i=0;i<ids.size()&&!taken;++i){
            auto a=ids[(i+ids.size()-1)%ids.size()],b=ids[i],c=ids[(i+1)%ids.size()];
            if(turn(p[a],p[b],p[c])<=eps)continue;
            bool hit=false;
            for(auto n:ids)if(n!=a&&n!=b&&n!=c&&onOrIn(p[n],p[a],p[b],p[c])){hit=true;break;}
            if(hit)continue;
            staged.push_back({p[a],p[b],p[c]});ids.erase(ids.begin()+i);taken=true;
        }
        if(!taken)throw std::invalid_argument("degenerate clip ear");
    }
    if(turn(p[ids[0]],p[ids[1]],p[ids[2]])<=eps)throw std::invalid_argument("degenerate final clip ear");
    staged.push_back({p[ids[0]],p[ids[1]],p[ids[2]]});
    pieces=std::move(staged);endSlot=std::move(last);++generation;return true;
}
void ClipScope::finish(const std::string& visited){
    if(!pieces.empty()&&visited==endSlot){pieces.clear();endSlot.clear();++generation;}
}
std::vector<DrawTri> ClipScope::clip(const DrawTri& input)const{
    if(pieces.empty())return {input};
    std::vector<DrawTri> out;
    for(const auto& mask:pieces){
        std::vector<DrawVertex> poly(input.begin(),input.end());
        for(int side=0;side<3&&!poly.empty();++side){
            std::vector<DrawVertex> next;
            auto a=mask[side],b=mask[(side+1)%3];
            auto prev=poly.back();double dp=turn(a,b,prev.xy);
            for(auto v:poly){
                double dc=turn(a,b,v.xy);bool was=dp>=-eps,now=dc>=-eps;
                if(now!=was)next.push_back(mix(prev,v,std::clamp(dp/(dp-dc),0.,1.)));
                if(now)next.push_back(v);
                prev=v;dp=dc;
            }
            poly=std::move(next);
        }
        for(std::size_t i=1;i+1<poly.size();++i)
            if(std::abs(turn(poly[0].xy,poly[i].xy,poly[i+1].xy))>eps)out.push_back({poly[0],poly[i],poly[i+1]});
    }
    return out;
}
void PacketStream::append(std::string slot,bool visible,DrawKey key,const std::vector<DrawTri>& input){
    if(visible){
        key.clipGeneration=scope.generation;
        std::vector<DrawTri> tris;for(const auto& t:input){auto clipped=scope.clip(t);tris.insert(tris.end(),clipped.begin(),clipped.end());}
        if(!tris.empty()){
            auto reason=packets.empty()?"first":changed(packets.back().key,key);
            if(!reason.empty()){reasons.push_back(reason);packets.push_back({key,{},{}});}
            auto& p=packets.back();p.triangles.insert(p.triangles.end(),tris.begin(),tris.end());p.slots.push_back(slot);
        }
    }
    scope.finish(slot);
}
}
