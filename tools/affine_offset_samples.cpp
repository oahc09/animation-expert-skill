#include "affine2.hpp"
#include <cmath>
#include <iomanip>
#include <iostream>
using namespace anim;
int main(){const double pi=std::acos(-1.);auto b=Affine2::axes({},170*pi/180,0,0,{1,1});auto t=Affine2::axes({},-170*pi/180,0,0,{1,1});
for(double offset:{0.,170.})for(int turns:{0,1})for(double mix:{0.,.5,1.}){Constraint2 c;c.weight={0,mix,0,0};c.rotationOffset=offset*pi/180;c.extraTurns=turns;
auto r=apply2(c,"ear",b,{},t,{}, {},{});std::cout<<std::setprecision(17)<<offset<<" "<<turns<<" "<<mix<<" "<<std::atan2(r.world.x.y,r.world.x.x)*180/pi<<"\n";}}
