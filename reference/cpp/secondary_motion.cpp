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
    if(!std::isfinite(e.bendLimit)||e.bendLimit<0||e.bendLimit>3.141592653589794||
        !std::isfinite(e.bendCompliance)||e.bendCompliance<0)throw std::invalid_argument("invalid bend");
    for(auto& o:e.obstacles)if(!finite(o.center)||!std::isfinite(o.radius)||o.radius<=0||glm::distance(e.root,o.center)<o.radius)
        throw std::invalid_argument("invalid obstacle or root inside circle");
    std::array<double,6> invMass{0,1,1,1,1,1};auto pins=e.pins;
    if(pins[0] && glm::distance(*pins[0],e.root)>1e-10)throw std::invalid_argument("inconsistent pinned root");
    pins[0]=e.root;
    for(size_t j=0;j<pins.size();++j)if(pins[j]){
        const auto x=*pins[j];if(!finite(x)||glm::dot(e.normal,x)<e.offset)throw std::invalid_argument("pin inside surface");
        for(auto& c:e.obstacles)if(glm::distance(c.center,x)<c.radius)throw std::invalid_argument("pin inside circle");
        if(j&&pins[j-1]&&std::abs(glm::distance(*pins[j-1],x)-rest)>1e-6)throw std::invalid_argument("incompatible adjacent pins");
        invMass[j]=0;
    }
    auto p=pos,v=vel;
    p[0]=e.root;v[0]=V2(0);
    for(std::size_t i=1;i<p.size();++i){
        if(pins[i]){p[i]=*pins[i];v[i]=V2(0);continue;}
        if(model==SecondaryModel::TargetSpring){
            V2 target=e.root+V2(0,-rest*i)+e.acceleration*(i*.001);
            for(int j=0;j<2;++j){Spring1D s{pos[i][j],vel[i][j],8,1};s.advance(target[j],h);p[i][j]=s.x;v[i][j]=s.v;}
        }else if(model==SecondaryModel::VerletLengths){
            p[i]+=(pos[i]-prev[i])*std::exp(-1.5*h)+e.acceleration*h*h;
        }else p[i]+=vel[i]*(std::exp(-1.5*h)*h)+e.acceleration*h*h;
    }
    // Revisit length and contact alternately; target springs deliberately do not enforce bone lengths.
    std::array<double,5> lambda{};std::array<double,4> bend{}; const double a=model==SecondaryModel::XPBD?compliance/(h*h):0;
    for(int k=0;k<(model==SecondaryModel::TargetSpring?1:24);++k){
        if(model!=SecondaryModel::TargetSpring) for(int j=1;j<=5;++j){
            const V2 d=p[j]-p[j-1];const double len=glm::length(d),w=invMass[j-1],z=invMass[j];
            if(w+z==0.)continue;
            const V2 n=len>1e-12?d/len:V2(0,-1);
            const double dl=(rest-len-a*lambda[j-1])/(z+w+a);
            lambda[j-1]+=dl;p[j-1]-=w*dl*n;p[j]+=z*dl*n;
        }
        if(model!=SecondaryModel::TargetSpring && e.bendLimit<3.141592653589793)for(int j=1;j<5;++j){
            auto a0=p[j]-p[j-1],b0=p[j+1]-p[j];auto aa=glm::dot(a0,a0),bb=glm::dot(b0,b0);
            if(aa<1e-16||bb<1e-16)continue;
            auto angle=std::atan2(a0.x*b0.y-a0.y*b0.x,glm::dot(a0,b0));
            auto C=std::abs(angle)-e.bendLimit;
            if(C<=0.){bend[j-1]=0;continue;}
            double sign=angle<0?-1.:1.;auto g0=sign*V2(-a0.y,a0.x)/aa,g2=sign*V2(-b0.y,b0.x)/bb,g1=-g0-g2;
            double w0=invMass[j-1],w1=invMass[j],w2=invMass[j+1],alpha=model==SecondaryModel::XPBD?e.bendCompliance/(h*h):0.;
            double denom=w0*glm::dot(g0,g0)+w1*glm::dot(g1,g1)+w2*glm::dot(g2,g2);if(denom<1e-14)continue;
            double dl=(-C-alpha*bend[j-1])/(denom+alpha);
            bend[j-1]+=dl;p[j-1]+=w0*dl*g0;p[j]+=w1*dl*g1;p[j+1]+=w2*dl*g2;
        }
        for(int j=1;j<=5;++j){
            if(invMass[j]==0.)continue;
            const double gap=glm::dot(e.normal,p[j])-e.offset;
            if(gap<0){p[j]-=e.normal*gap;if(model==SecondaryModel::TargetSpring)v[j]-=e.normal*std::min(0.,glm::dot(e.normal,v[j]));}
            for(auto& circle:e.obstacles){
                auto d=p[j]-circle.center;double len=glm::length(d);
                if(len<circle.radius){V2 n=len>1e-10?d/len:e.normal;p[j]=circle.center+circle.radius*n;
                    if(model==SecondaryModel::TargetSpring)v[j]-=n*std::min(0.,glm::dot(n,v[j]));}
            }
        }
    }
    for(int i=1;i<=5;++i){if(pins[i])v[i]=V2(0);else if(model!=SecondaryModel::TargetSpring)v[i]=(p[i]-pos[i])/h;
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
        m.penetration=std::max(m.penetration,e.offset-glm::dot(e.normal,pos[i]));
        for(auto& c:e.obstacles)m.penetration=std::max(m.penetration,c.radius-glm::distance(pos[i],c.center));
        if(i<5){auto a=pos[i]-pos[i-1],b=pos[i+1]-pos[i];double angle=std::atan2(a.x*b.y-a.y*b.x,glm::dot(a,b));
             m.bendExcess=std::max(m.bendExcess,std::abs(angle)-e.bendLimit);}}return m;
}
}
