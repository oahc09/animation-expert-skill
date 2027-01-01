#include "secondary_motion.hpp"
#include <algorithm>
#include <cmath>
#include <limits>
#include <stdexcept>
namespace anim {
namespace {
constexpr double h=1./120, rest=.10;
bool finite(V2 v){return std::isfinite(v.x)&&std::isfinite(v.y);}
}
SecondaryMotion::SecondaryMotion(SecondaryModel m,double c):model(m),compliance(c) {
    if(!std::isfinite(c)||c<0)throw std::invalid_argument("compliance");
    reset();
}
void SecondaryMotion::reset(V2 root){
    if(!finite(root))throw std::invalid_argument("root");
    for(std::size_t i=0;i<pos.size();++i){pos[i]=prev[i]=root+V2(0,-rest*i);vel[i]=V2(0);}
    steps=credit=0;
}
void SecondaryMotion::teleport(V2 d){
    if(!finite(d))throw std::invalid_argument("displacement");
    auto p=pos,q=prev;
    for(std::size_t i=0;i<p.size();++i){p[i]+=d;q[i]+=d;if(!finite(p[i])||!finite(q[i]))throw std::overflow_error("teleport");}
    pos=p;prev=q;
}
void SecondaryMotion::step(const ChainEnvironment& e){
    if(!finite(e.root)||!finite(e.acceleration)||!finite(e.normal)||!std::isfinite(e.offset)||
        std::abs(glm::length(e.normal)-1)>1e-8||glm::dot(e.normal,e.root)<e.offset)
        throw std::invalid_argument("chain driver or anchored root inside surface");
    auto p=pos,v=vel;
    p[0]=e.root;v[0]=V2(0);
    for(std::size_t i=1;i<p.size();++i){
        if(model==SecondaryModel::TargetSpring){
            V2 target=e.root+V2(0,-rest*i)+e.acceleration*(i*.001);
            for(int j=0;j<2;++j){Spring1D s{pos[i][j],vel[i][j],8,1};s.advance(target[j],h);p[i][j]=s.x;v[i][j]=s.v;}
        }else if(model==SecondaryModel::VerletLengths){
            p[i]+=(pos[i]-prev[i])*std::exp(-1.5*h)+e.acceleration*h*h;
        }else p[i]+=vel[i]*(std::exp(-1.5*h)*h)+e.acceleration*h*h;
    }
    // Revisit length and contact alternately; target springs deliberately do not enforce bone lengths.
    std::array<double,5> lambda{}; const double a=model==SecondaryModel::XPBD?compliance/(h*h):0;
    for(int k=0;k<(model==SecondaryModel::TargetSpring?1:24);++k){
        if(model!=SecondaryModel::TargetSpring) for(int j=1;j<=5;++j){
            const V2 d=p[j]-p[j-1];const double len=glm::length(d),w=j==1?0.:1.;
            const V2 n=len>1e-12?d/len:V2(0,-1);
            const double dl=(rest-len-a*lambda[j-1])/(1+w+a);
            lambda[j-1]+=dl;p[j-1]-=w*dl*n;p[j]+=dl*n;
        }
        for(int j=1;j<=5;++j){
            const double gap=glm::dot(e.normal,p[j])-e.offset;
            if(gap<0){p[j]-=e.normal*gap;if(model==SecondaryModel::TargetSpring)v[j]-=e.normal*std::min(0.,glm::dot(e.normal,v[j]));}
        }
    }
    for(int i=1;i<=5;++i){if(model!=SecondaryModel::TargetSpring)v[i]=(p[i]-pos[i])/h;
        if(!finite(v[i])||!finite(p[i]))throw std::overflow_error("nonfinite secondary pose");}
    prev=pos;pos=p;vel=v;
}
unsigned SecondaryMotion::advance(Time elapsed,const Driver& drive,unsigned budget){
    if(elapsed<0||!budget||!drive)throw std::invalid_argument("advance");
    if(!elapsed)return 0;
    if(std::uint64_t(elapsed)>(std::numeric_limits<std::uint64_t>::max()-credit)/120)
        throw std::overflow_error("substep debt");
    auto next=*this;next.credit+=std::uint64_t(elapsed)*120;unsigned consumed=0;
    while(next.credit>=1000000&&consumed<budget){next.step(drive(next.steps+1));++next.steps;++consumed;next.credit-=1000000;}
    *this=next;return consumed;
}
SecondaryMotion::Points SecondaryMotion::poseOnly()const{
    const double f=std::min(1.,credit/1000000.);
    Points p;for(std::size_t i=0;i<p.size();++i)p[i]=glm::mix(prev[i],pos[i],f);return p;
}
ChainMetrics SecondaryMotion::metrics(const ChainEnvironment& e)const{
    ChainMetrics m;for(int i=1;i<=5;++i){
        m.kinetic+=.5*glm::dot(vel[i],vel[i]);m.stretch=std::max(m.stretch,std::abs(glm::distance(pos[i],pos[i-1])/rest-1));
        m.penetration=std::max(m.penetration,e.offset-glm::dot(e.normal,pos[i]));}return m;
}
}
