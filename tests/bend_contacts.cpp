#include "secondary_motion.hpp"
#include "rig_checks.hpp"
#include <cmath>
#include <fstream>
#include <iomanip>
using namespace anim;
namespace {
ChainEnvironment env(std::uint64_t tick,bool bend){
    ChainEnvironment e;e.offset=-.55;e.acceleration.x=tick<=90?8.*std::sin(tick*.071):0.;e.bendLimit=bend?.43:3.141592653589793;
    // Two moving circles sweep opposite sides briefly; then withdraw so settling can be measured.
    double a=tick<=100?std::sin(tick*.035):0.;
    e.obstacles={{{-.12+.105*a,-.26},.055},{{.145-.095*a,-.41},.070}};
    if(tick>130){double u=std::min(1.,(tick-130)/45.);e.obstacles[0].center.x-=.4*u;e.obstacles[1].center.x+=.4*u;}
    return e;
}
Time us(int n){return (n*1000000LL+119)/120;}
}
int main(int argc,char** argv)try{
    double maxStretch=0,maxPen=0,maxBend=0,unrestricted=0,peakEnergy=0;std::array<unsigned,2> contacts{};int lastOutside=0;
    SecondaryMotion limited(SecondaryModel::XPBD),free(SecondaryModel::XPBD);
    std::vector<SecondaryMotion::Points> truth{limited.points()};
    for(int i=1;i<=1800;++i){
        limited.advance(us(i)-us(i-1),[](auto n){return env(n,true);});
        free.advance(us(i)-us(i-1),[](auto n){return env(n,false);});auto e=env(i,true);
        auto m=limited.metrics(e);auto f=free.metrics(e);maxStretch=std::max(maxStretch,m.stretch);maxPen=std::max(maxPen,m.penetration);
        maxBend=std::max(maxBend,m.bendExcess);unrestricted=std::max(unrestricted,f.bendExcess);peakEnergy=std::max(peakEnergy,m.kinetic);
        for(unsigned c=0;c<2;++c)for(unsigned j=1;j<6;++j)
            if(std::abs(glm::distance(limited.points()[j],e.obstacles[c].center)-e.obstacles[c].radius)<1e-6)++contacts[c];
        // Must remain settled through the remainder of 15 s, not merely cross the threshold once.
        if(i>=175&&(std::abs(limited.points().back().x)>.01||m.kinetic>.001))lastOutside=i;
        truth.push_back(limited.points());
    }
    CHECK(contacts[0]&&contacts[1]);CHECK(maxStretch<.02&&maxPen<1e-7&&maxBend<.01&&unrestricted>maxBend+.1);
    CHECK(lastOutside>175&&lastOutside<1760);
    for(int fps:{30,60,120}){
        SecondaryMotion s(SecondaryModel::XPBD);
        for(int j=1;j<=15*fps;++j){int k=j*120/fps;s.advance(us(k)-us((j-1)*120/fps),[](auto n){return env(n,true);});
            for(int b=0;b<=5;++b)CHECK(glm::distance(s.points()[b],truth[k][b])<1e-12);}
    }
    // Two pinned material points, including a non-root one. Moving root onto its original first
    // joint makes the first distance gradient degenerate before the fallback direction is used.
    SecondaryMotion pins(SecondaryModel::XPBD);auto pinned=[](auto){
        ChainEnvironment e;e.normal={1,0};e.offset=-1;e.root={0,-.10};e.pins[3]=V2(.01,-.31);e.acceleration={0,0};return e;};
    for(int k=1;k<=45;++k){pins.advance(us(k)-us(k-1),pinned);CHECK(pins.points()[0]==V2(0,-.1)&&pins.points()[3]==V2(.01,-.31));
        for(auto xy:pins.points())CHECK(std::isfinite(xy.x)&&std::isfinite(xy.y));}
    CHECK(pins.metrics(pinned(45)).stretch<.02);
    auto st=pins.points();bool badPin=false;
    try{pins.advance(10000,[&](auto n){auto e=pinned(n);e.pins[1]=e.root;return e;});}catch(const std::invalid_argument&){badPin=true;}
    CHECK(badPin&&pins.points()==st);
    auto old=limited.points();auto tick=limited.tick();bool caught=false;
    try{limited.advance(10000,[](auto n){auto e=env(n,true);e.obstacles[0].center=e.root;return e;});}
    catch(const std::invalid_argument&){caught=true;}
    CHECK(caught&&limited.tick()==tick&&limited.points()==old);
    std::cout<<"contacts "<<contacts[0]<<","<<contacts[1]<<" stretch "<<maxStretch<<" penetration "<<maxPen<<" bendExcess "<<maxBend<<" freeExcess "<<unrestricted<<" last unsettled "<<lastOutside<<"\n";
    if(argc==2){std::ofstream of(argv[1]);of<<std::setprecision(10)<<"{\n  \"host\": \"2D XPBD; fixed 120 Hz, 15 seconds, display 30/60/120 identical\",\n  \"contacts\": ["<<contacts[0]<<","<<contacts[1]<<"], \"maxStretch\": "<<maxStretch<<", \"maxPenetration\": "<<maxPen<<", \"maxBendExcessRad\": "<<maxBend<<", \"unconstrainedExcessRad\": "<<unrestricted<<", \"peakKinetic\": "<<peakEnergy<<", \"withdrawnAtTick\": 175, \"settledFromTick\": "<<lastOutside+1<<", \"recoverySeconds\": "<<(lastOutside+1-175)/120.<<"\n}\n";}
    return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
