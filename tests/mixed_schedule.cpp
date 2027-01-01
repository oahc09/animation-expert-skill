#include <algorithm>
#include "rig_checks.hpp"
#include "secondary_motion.hpp"
#include <fstream>
#include <iomanip>
using namespace anim;
int main(int argc,char**argv)try{
 CHECK(argc>=2);auto text=readFile(argv[1]);auto owner=Rig2D::parse(text);
 CHECK((owner.constraints==std::vector<std::string>{"path","turn","prop"}));
 auto population=std::vector<Rig2D>(100,owner);auto& live=population[41];auto pose=live.bones.rest;
 SecondaryMotion spring(SecondaryModel::XPBD,.00002);auto drive=[](std::uint64_t k){ChainEnvironment e;e.root={.32*std::sin(k*.03),.19*std::cos(k*.03)};e.acceleration={1.5*std::sin(k*.08),-9.81};e.offset=-4;return e;};
 spring.reset(drive(0).root);double maxError=0,spanMin=1000,spanMax=-1000;int variant=0,skipped=0;std::ofstream out;
 if(argc==3){out.open(argv[2]);out<<std::setprecision(17)<<"frame,tick,driverX,driverY,targetX,targetY,tipX,tipY,error,recomputed\n";}
 for(int i=0;i<=120;++i){
    spring.advance(i?8334:0,drive);auto point=spring.points().back();pose[4].t={point.x+1.3,point.y+1.7,0};
    live.update(pose);UpdateState2D fresh;CHECK(live.world==fresh.evaluate(*owner.updatePlan,pose,true));
    auto fk=owner.bones.fk(pose);auto q=V2(fk[7][3])*.16+V2(pose[4].t)*.48+V2(fk[2][3])*.36;
    auto origin=V2(fk[3][3]);auto target=origin+glm::normalize(q-origin)*2.3*1.4;
    auto err=std::max({glm::length(V2(live.world[1][3])-q),glm::length(V2(live.world[0][3])-target),glm::length(V2(live.world[6][3])-target)});
    maxError=std::max(maxError,err);CHECK(err<1e-10);spanMin=std::min(spanMin,target.y);spanMax=std::max(spanMax,target.y);
    for(const auto&x:live.instance.trace){CHECK(x.id!="island@setup");if(x.id=="arm@turn")++variant;}
    for(size_t j=0;j<population.size();j++)if(j!=41)CHECK(population[j].instance.revisions==owner.instance.revisions&&population[j].world==owner.world&&population[j].updatePlan==owner.updatePlan);
    if(out)out<<i<<','<<spring.tick()<<','<<pose[4].t.x<<','<<pose[4].t.y<<','<<q.x<<','<<q.y<<','<<target.x<<','<<target.y<<','<<err<<','<<live.instance.trace.size()<<'\n';
    live.update(pose);if(live.instance.trace.empty())++skipped;
 }
 CHECK(spring.tick()==120 && variant>100 && skipped==121 && spanMax-spanMin>.08);
 const std::string token="\"driver\"";const auto pos=text.find(token,text.find("\"controls\""));CHECK(pos!=std::string::npos);text.replace(pos,token.size(),"\"follow\"");
 rejects([&]{Rig2D::parse(text);},"path -> follow -> path");
 std::cout<<"121 shared-asset dirty/forced stages; 120 physical-model ticks, 99 isolated controls; error "<<maxError<<" tip excursion "<<spanMax-spanMin<<"\n";
}catch(const std::exception&e){std::cerr<<e.what()<<"\n";return 1;}
