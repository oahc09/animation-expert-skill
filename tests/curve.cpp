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
    CHECK(jump(.15,1)==-12 && jump(.92,2)==-8 && std::abs(jump(1,2))<1e-6);
} catch(const std::exception& e) {std::cerr<<e.what()<<"\n"; return 1;}
