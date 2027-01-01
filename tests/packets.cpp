#include "draw_packet.hpp"
#include <iostream>
#include <stdexcept>
#include <algorithm>
using namespace anim;
#define CHECK(x) do{if(!(x))throw std::runtime_error(#x);}while(false)
double cross(V2 a,V2 b,V2 c){return (b.x-a.x)*(c.y-a.y)-(b.y-a.y)*(c.x-a.x);}
DrawVertex v(double x,double y){return {{x,y},{.2+x*.02,.3+y*.03},{x,y,x+y,.5},{.5+x*.2,0,y*.1,1}};}
int main(){
    DrawTri slab={v(-2,-2),v(28,-2),v(-2,28)};
    std::vector<V2> l={{0,0},{10,0},{10,4},{4,4},{4,10},{0,10}};
    for(int mirror=0;mirror<2;++mirror){
        ClipScope scope;
        if(mirror){std::reverse(l.begin(),l.end());std::swap(slab[1],slab[2]);}
        CHECK(scope.begin(l,"hidden-end"));CHECK(!scope.begin({{0,0},{1,0},{0,1}},"other"));
        auto output=scope.clip(slab);double area=0,maxDiff=0;
        for(auto t:output){
            double signedArea=cross(t[0].xy,t[1].xy,t[2].xy)*.5;area+=std::abs(signedArea);
            CHECK(mirror?signedArea<0:signedArea>0);
            for(auto a:t){
                auto oracle=v(a.xy.x,a.xy.y);
                maxDiff=std::max({maxDiff,glm::length(a.uv-oracle.uv),glm::length(a.light-oracle.light),glm::length(a.dark-oracle.dark)});
            }
        }
        CHECK(std::abs(area-64.)<1e-8&&maxDiff<1e-10);
        unsigned covered=0;
        for(int y=0;y<12;++y)for(int x=0;x<12;++x){
            // Off-diagonal subsample: no point lies on an internal triangulation edge.
            V2 s(x+.319,y+.673);unsigned hits=0;
            for(auto t:output){
                double a=cross(t[0].xy,t[1].xy,s),b=cross(t[1].xy,t[2].xy,s),c=cross(t[2].xy,t[0].xy,s);
                if((a>0&&b>0&&c>0)||(a<0&&b<0&&c<0))++hits;
            }
            CHECK(hits==static_cast<unsigned>((x<10&&y<4)||(x<4&&y<10)));covered+=hits;
        }
        CHECK(covered==64);scope.finish("wrong");CHECK(!scope.pieces.empty());scope.finish("hidden-end");CHECK(scope.pieces.empty());
    }
    DrawKey a{"A","shader","over","xyuv2color",true,0},b=a;b.texture="B";PacketStream p;
    p.append("s0",true,a,{slab});p.append("s1",true,a,{slab});p.append("s2",true,b,{slab});p.append("s3",true,a,{slab});
    CHECK(p.packets.size()==3&&p.packets[0].slots.size()==2&&p.packets[1].slots[0]=="s2");
    p.scope.begin(l,"hidden");p.append("clipped",true,a,{slab});p.append("hidden",false,b,{});p.append("outside",true,a,{slab});
    CHECK(p.packets.size()==5&&p.reasons[3]=="clip-generation"&&p.reasons[4]=="clip-generation");
    CHECK(p.packets.back().triangles.size()==1);a.premultiplied=false;p.append("straight",true,a,{slab});CHECK(p.reasons.back()=="alpha-mode");
    try{p.scope.begin({{0,0},{2,2},{0,2},{2,0}},"end");CHECK(false);}catch(const std::invalid_argument&){}
    CHECK(p.scope.pieces.empty());
    std::cout<<"Concave mask: two windings, analytic area=64, 288 independent samples, interpolated UV and two colours. Adjacent-only packets preserve order and hidden end slots.\n";
}
