#include "affine2.hpp"
#include <iostream>
#include <fstream>
#include <iomanip>
#include <cmath>
#include <stdexcept>
using namespace anim;
#define CHECK(x) do{if(!(x))throw std::runtime_error(#x);}while(false)
constexpr double pi=3.141592653589793;
bool near(V2 a,V2 b){return glm::length(a-b)<1e-9;}
bool same(Affine2 a,Affine2 b){return near(a.x,b.x)&&near(a.y,b.y)&&near(a.t,b.t);}
int main(int argc,char** argv){
    auto p=Affine2::axes({10,20},pi/2,0,0,{1,1});Affine2 child;child.t={3,0};
    CHECK(near(inherit2(p,child,PlaneInheritance::Full).t,{10,23}));
    auto shear=Affine2::axes({5,-3},.6,.13,-.25,{-2,3});
    auto moving=Affine2::axes({1,-2},-.32,.2,.38,{.7,1.8});auto only=inherit2(shear,moving,PlaneInheritance::ParentPosition);
    CHECK(near(only.x,moving.x)&&near(only.y,moving.y)&&near(only.t,shear.point(moving.t)));
    CHECK(inherit2(shear,moving,PlaneInheritance::OrthoWithMirror).det()<0);
    CHECK(inherit2(shear,moving,PlaneInheritance::OrthoNoMirror).det()>0);
    CHECK(Affine2::axes({},0,0,0,{-2,-3}).det()>0);
    CHECK(same(shear.inverse()->thenLocal(shear),Affine2{}));
    auto left=Affine2::axes({},170*pi/180,0,0,{1,1});auto right=Affine2::axes({},-170*pi/180,0,0,{1,1});
    Constraint2 c;c.weight={0,.5,0,0};
    CHECK(near(apply2(c,"tip",left,{},right,{}, {},{}).world.x,{-1,0}));
    c.extraTurns=1;CHECK(near(apply2(c,"tip",left,{},right,{}, {},{}).world.x,{1,0}));
    // Offset belongs INSIDE the chosen shortest arc. Wrapping before adding it
    // can reach the right endpoint via the wrong half-turn at fractional mix.
    c.extraTurns=0;c.rotationOffset=170*pi/180;
    auto shortOffset=apply2(c,"offset-ear",left,{},right,{}, {},{});
    CHECK(near(shortOffset.world.x,{std::cos(85*pi/180),std::sin(85*pi/180)}));
    c.extraTurns=1;
    auto winding=apply2(c,"offset-ear",left,{},right,{}, {},{});
    CHECK(near(winding.world.x,{-std::cos(85*pi/180),-std::sin(85*pi/180)}));
    // An independent vector construction: rotate the target axis, then atan2(cross,dot).
    // Nonuniform mirrored parents make projected angles different in world and local modes.
    auto independent=[](V2 v,double angle){return V2(std::cos(angle)*v.x-std::sin(angle)*v.y,std::sin(angle)*v.x+std::cos(angle)*v.y);};
    for(int i=0;i<240;++i)for(bool world:{false,true}){
        c.inWorld=world;c.relative=false;c.weight={0,(i%11)/10.,0,0};c.extraTurns=(i%3)-1;
        c.rotationOffset=(i*.677-13.7);
        auto B=Affine2::axes({2,3},i*.873,.31,-.14,{.8,1.2});
        auto T=Affine2::axes({1,-1},-i*.29,.19,.21,{-1.3,.7});
        auto P=Affine2::axes({8,6},.47,.2,-.45,{-1.2,2.1});
        auto Q=Affine2::axes({0,4},-.3,-.2,.3,{2.,-.9});
        V2 u=glm::normalize((world?P.thenLocal(B):B).x);
        V2 v=independent(glm::normalize((world?Q.thenLocal(T):T).x),c.rotationOffset);
        double delta=std::atan2(u.x*v.y-u.y*v.x,glm::dot(u,v));
        auto actual=apply2(c,"fixture",B,P,T,{},Q,{});
        CHECK(actual.valid && near(glm::normalize((world?actual.world:actual.local).x),independent(u,c.weight.angle*(delta+c.extraTurns*2*pi))));
    }
    c.inWorld=true;c.extraTurns=0;c.rotationOffset=0;
    auto target=Affine2::axes({2,4},-.7,.1,.22,{1.8,-.9}), targetP=Affine2::axes({-2,6},.2,.14,-.17,{.9,1.45});
    auto rest=Affine2::axes({1,-1},.4,.07,-.17,{1.3,-.7});c.extraTurns=0;c.weight={1,1,1,1};
    Applied2 baseline{moving,shear.thenLocal(moving),true,{}};
    for(bool world:{false,true})for(bool relative:{false,true}){
        c.inWorld=world;c.relative=relative;auto o=apply2(c,"ear",moving,shear,target,rest,targetP,baseline);
        CHECK(o.valid&&same(shear.thenLocal(o.local),o.world));
        if(!relative)CHECK(same(o.world,world?targetP.thenLocal(target):shear.thenLocal(target)));
        else {
            auto neutral=apply2(c,"ear",moving,shear,rest,rest,targetP,baseline);CHECK(same(neutral.world,baseline.world));
            auto expected=world?baseline.world.t+targetP.vector(target.t-rest.t):shear.point(moving.t+target.t-rest.t);
            CHECK(near(o.world.t,expected));
        }
        auto live=o;
        for(int i=0;i<1000;++i)live=apply2(c,"ear",moving,shear,target,rest,targetP,live);
        CHECK(same(live.local,o.local)&&same(live.world,o.world));
        CHECK(near(live.world.point({.5,-.3}),shear.point(live.local.point({.5,-.3}))));
    }
    c.inWorld=true;c.relative=false;Affine2 singular{{1,0},{2,1e-14},{}};
    auto held=apply2(c,"ear",moving,singular,target,rest,targetP,baseline);
    CHECK(!held.valid&&held.diagnostic.find("ear")!=std::string::npos&&same(held.world,baseline.world));
    c.weight={0,0,0,0};auto id=apply2(c,"ear",moving,shear,target,rest,targetP,baseline);CHECK(same(id.local,moving)&&same(id.world,baseline.world));
    if(argc==2){
        std::ofstream csv(argv[1]);csv<<"name,x0,x1,y0,y1,det\n"<<std::setprecision(17);
        for(auto [name,m]:std::vector<std::pair<std::string,PlaneInheritance>>{{"Full",PlaneInheritance::Full},
            {"ParentPosition",PlaneInheritance::ParentPosition},{"OrthoWithMirror",PlaneInheritance::OrthoWithMirror},{"OrthoNoMirror",PlaneInheritance::OrthoNoMirror}}){
            auto v=inherit2(shear,moving,m);csv<<name<<','<<v.x.x<<','<<v.x.y<<','<<v.y.x<<','<<v.y.y<<','<<v.det()<<'\n';
        }
        CHECK(csv.good());
    }
    std::cout<<"Four source-relative/world constraint modes × 1000 updates: static input stable; reflection, shear, offset frames, 170-to-minus-170 and singular hold pass.\n";
}
