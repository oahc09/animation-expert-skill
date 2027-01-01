#include "secondary_motion.hpp"
#include <algorithm>
#include <cstdlib>
#include <cmath>
#include <fstream>
#include <iostream>
#include <stdexcept>
using namespace anim;
#define CHECK(x) do{if(!(x))throw std::runtime_error(#x);}while(false)
ChainEnvironment drive(std::uint64_t n){
    ChainEnvironment e;e.acceleration.x=n<150?-30.:4*std::sin(n*.07);return e;
}
double err(SecondaryMotion::Points a,SecondaryMotion::Points b){double e=0;for(int i=0;i<6;++i)e=std::max(e,glm::distance(a[i],b[i]));return e;}
int main(int argc,char** argv){
    std::ofstream trace;if(argc==2){trace.open(argv[1]);CHECK(trace);trace<<"model,tick,tip_x,tip_y,kinetic,stretch,penetration\n";}
    for(auto model:{SecondaryModel::TargetSpring,SecondaryModel::VerletLengths,SecondaryModel::XPBD}){
        const double compliance=model==SecondaryModel::XPBD?5e-7:0;
        SecondaryMotion ref(model,compliance),mirror(model,compliance);auto mirrored=[](auto n){auto e=drive(n);e.acceleration.x*=-1;e.normal.x*=-1;return e;};
        std::vector<SecondaryMotion::Points> truth{ref.points()};bool touched=false;double maxStretch=0;
        for(int n=1;n<=360;++n){const auto us=(n*1000000LL+119)/120-((n-1)*1000000LL+119)/120;
            ref.advance(us,drive);mirror.advance(us,mirrored);CHECK(ref.tick()==unsigned(n));
            const auto p=ref.points(),q=mirror.points();truth.push_back(p);auto m=ref.metrics(drive(n));maxStretch=std::max(maxStretch,m.stretch);
            for(int j=1;j<6;++j){CHECK(std::abs(p[j].x+q[j].x)<1e-10&&std::abs(p[j].y-q[j].y)<1e-10);touched|=std::abs(p[j].x+.12)<1e-8;}
            CHECK(m.penetration<1e-10&&std::isfinite(m.kinetic)&&glm::length(p[0])==0);
            if(trace)trace<<int(model)<<','<<n<<','<<p[5].x<<','<<p[5].y<<','<<m.kinetic<<','<<m.stretch<<','<<m.penetration<<"\n";
        }
        CHECK(touched);if(model!=SecondaryModel::TargetSpring)CHECK(maxStretch<.02);
        for(int rate:{30,60,120}){SecondaryMotion s(model,compliance);for(int i=1;i<=rate*3;++i){auto t=(i*1000000LL+rate-1)/rate,old=((i-1)*1000000LL+rate-1)/rate;
            s.advance(t-old,drive);CHECK(s.tick()==unsigned(i*120/rate));CHECK(err(s.points(),truth[s.tick()])<1e-12);}}
        SecondaryMotion scrub(model,compliance);scrub.advance(500000,drive,120);auto saved=scrub;
        scrub.advance(300000,drive,120);CHECK(err(scrub.points(),truth[96])<1e-12);
        scrub=saved;scrub.advance(200000,drive,120);CHECK(err(scrub.points(),truth[84])<1e-12);
        auto snapshot=ref;auto pos=ref.poseOnly();
        for(int i=0;i<240;++i){CHECK(!ref.advance(0,drive));CHECK(err(ref.poseOnly(),pos)==0);}
        CHECK(ref.tick()==snapshot.tick());ref.advance(8334,drive);snapshot.advance(8334,drive);CHECK(err(ref.points(),snapshot.points())==0);
        auto shifted=ref;V2 d(8,-3);shifted.teleport(d);
        for(int i=0;i<25;++i){auto moved=[&](auto n){auto e=drive(n);e.root+=d;e.offset+=glm::dot(e.normal,d);return e;};
            ref.advance(8334,drive);shifted.advance(8334,moved);
            for(int j=0;j<6;++j)CHECK(glm::length(shifted.points()[j]-ref.points()[j]-d)<1e-9);}
        SecondaryMotion budget(model,compliance);budget.advance(100000,drive,2);CHECK(budget.tick()==2&&budget.pendingUnits()==10000000);
        budget.advance(1,drive,20);CHECK(budget.tick()==12&&budget.pendingUnits()==120);CHECK(err(budget.points(),truth[12])<1e-12);
        auto unchanged=budget;bool rejected=false;try{budget.advance(50000,[](auto n){auto e=drive(n);if(n==15)e.normal={0,0};return e;});}catch(const std::invalid_argument&){rejected=true;}
        CHECK(rejected&&budget.tick()==unchanged.tick()&&budget.pendingUnits()==unchanged.pendingUnits()&&err(budget.points(),unchanged.points())==0);
        std::cout<<"model="<<int(model)<<" ticks=360 rates=30/60/120 peak-stretch="<<maxStretch<<" floor-contact=yes\n";
    }
}
