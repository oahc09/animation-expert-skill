#include "curve.hpp"
#include <algorithm>
#include <cmath>
#include <iostream>
#include <string>
using namespace anim;
#define CHECK(x) do { if (!(x)) throw std::runtime_error(#x); } while(false)
using C=CurveSampler;
double jump(double t,int version) {
    if (!version) return 100*(1-std::abs(2*t-1));
    if (t<.15) return -12*C::ease(t/.15,{.42,0},{.58,1});
    if (t<.5) return C::hermite((t-.15)/.35,.35,-12,100,0,0);
    if (version==1) return 100-400*(t-.5)*(t-.5);
    if (t<.88) return C::hermite((t-.5)/.38,.38,100,0,0,-400);
    if (t<.92) return C::hermite((t-.88)/.04,.04,0,-8,-400,0);
    return C::hermite((t-.92)/.08,.08,-8,0,0,0);
}
int main(int argc,char** argv) try {
    if (argc==2 && std::string(argv[1])=="--csv") {
        std::cout<<"seconds,linear,anticipation,cushion,v0,v1,v2\n";
        for(int i=0;i<=200;++i) {
            double t=i/200.;
            std::cout<<t;
            for(int k=0;k<3;++k) std::cout<<","<<jump(t,k);
            for(int k=0;k<3;++k) std::cout<<","<<(i?200*(jump(t,k)-jump(t-.005,k)):0);
            std::cout<<"\n";
        }
        return 0;
    }
    for(int i=0;i<=100;++i) {
        double t=i/100.;
        CHECK(std::abs(C::ease(t,{.3,.3},{.7,.7})-t)<1e-6);
    }
    CHECK(std::abs(C::ease(.5,{.42,0},{.58,1})-.5)<1e-6);
    CHECK(std::abs(C::ease(.125,{0,1./3},{0,2./3})-.5)<1e-6);
    CHECK(C::hermite(.5,2,0,1,1,0)==.75);
    CHECK(C::track(150,{0,100,300},{2,4,8})==5);
    try {C::track(1,{0,0},{1,2});CHECK(false);} catch(const std::invalid_argument&){}
    try {ArcLengthLUT zero({{{0,0},{0,0},{0,0},{0,0}}});CHECK(false);} catch(const std::invalid_argument&){}
    constexpr double k=.5522847498307936;
    ArcLengthLUT arc({{{1,0},{1,k},{k,1},{0,1}}});
    double prev=0, worst=0;
    for(int i=1;i<=64;++i) {
        auto p=arc.sample(i/64.);
        double angle=std::atan2(p.y,p.x);
        worst=std::max(worst,std::abs((angle-prev)*64/std::acos(0.)-1));
        prev=angle;
    }
    std::cout<<"max relative arc error: "<<worst<<"\n";
    CHECK(worst<=.01);
    using Path=std::array<Point,4>;
    Path linear={{{0,0},{0,0},{100,0},{100,0}}};
    PathSampler straight({linear},false);
    auto quarter=straight.at(25);
    CHECK(std::abs(straight.length()-100)<1e-9 && std::abs(quarter.position.x-25)<.001);
    CHECK(straight.at(0,{0,4}).usedPreviousTangent && straight.at(0,{0,4}).tangent.y==1);
    auto spaced=straight.chain(25,{10,15},2);
    CHECK(std::abs(spaced.at(2).position.x-75)<.001);
    auto rev=straight.revision();straight.replace({linear},false);CHECK(straight.revision()==rev);
    auto longer=linear;longer[2].x=longer[3].x=200;straight.replace({longer},false);
    CHECK(straight.revision()==rev+1 && straight.length()==200);
    try{straight.replace({linear,longer},false);CHECK(false);}catch(const std::invalid_argument&){}
    CHECK(straight.length()==200 && straight.revision()==rev+1);
    Path z={{{1,0},{1,0},{1,0},{1,0}}};
    Path q1={{{1,0},{1,k},{k,1},{0,1}}},q2={{{0,1},{-k,1},{-1,k},{-1,0}}},
         q3={{{-1,0},{-1,-k},{-k,-1},{0,-1}}},q4={{{0,-1},{k,-1},{1,-k},{1,0}}};
    PathSampler circle({z,q1,q2,q3,q4},true);
    auto before=circle.at(-.00001),after=circle.at(+.00001);
    CHECK(before.tangent.x*after.tangent.x+before.tangent.y*after.tangent.y>.99999);
    CHECK(before.segment==4 && after.segment==1);
    auto neg=circle.at(-.25*circle.length()),pos=circle.at(.75*circle.length());
    CHECK(std::hypot(neg.position.x-pos.position.x,neg.position.y-pos.position.y)<1e-12);
    double maxError=0.;double priorAngle=0;
    for(int i=1;i<=128;++i) {
        auto p=circle.at(i*circle.length()/128).position;
        double angle=std::atan2(p.y,p.x);if(i>64 && angle<1e-9) angle+=2*std::acos(-1.);
        maxError=std::max(maxError,std::abs((angle-priorAngle)/(2*std::acos(-1.)/128)-1));priorAngle=angle;
    }
    std::cout<<"closed path step max relative angular error "<<maxError<<"\n";
    CHECK(maxError<.01);
    CHECK(jump(.15,1)==-12 && jump(.92,2)==-8 && std::abs(jump(1,2))<1e-6);
} catch(const std::exception& e) {std::cerr<<e.what()<<"\n"; return 1;}
