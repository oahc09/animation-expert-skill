#include "scaled_hinge.hpp"
#include <algorithm>
#include <cmath>
#include <limits>
#include <stdexcept>
namespace anim {
HingePose2D solveScaledHinge2D(const Mat& m,V2 o,double a,double b,V2 sc,V2 world,int side,double oldE,double oldS){
    auto finite=[](V2 v){return std::isfinite(v.x)&&std::isfinite(v.y);};
    const V2 x{m[0].x,m[0].y},y{m[1].x,m[1].y},tr{m[3].x,m[3].y};
    if(!finite(o)||!finite(sc)||!finite(world)||!finite(x)||!finite(y)||!finite(tr)||
       !std::isfinite(a)||!std::isfinite(b)||!std::isfinite(oldE)||!std::isfinite(oldS)||a<=0||b<=0||
       sc.x==0||sc.y==0||(side!=1 && side!=-1))throw std::invalid_argument("invalid 2D hinge, signed scales or lengths");
    double det=x.x*y.y-x.y*y.x;
    if(!std::isfinite(det)||std::abs(det)<=1e-14*glm::length(x)*glm::length(y))throw std::invalid_argument("singular parent plane");
    V2 dd=world-tr;V2 target{(y.y*dd.x-y.x*dd.y)/det,(-x.y*dd.x+x.x*dd.y)/det};target-=o;
    double d=glm::length(target),sx=sc.x,sy=sc.y;
    // Squared radius as a quadratic in cos(elbow). Extremal radii can lie inside [-1,1],
    // unlike a circular two-link chain. Solve each monotone interval, including tangency.
    auto radial=[&](double c){return std::hypot(sx*(a+b*c),sy*b*std::sqrt(std::max(0.,1-c*c)));};
    double A=b*b*(sx*sx-sy*sy),B=2*sx*sx*a*b;
    if(!std::isfinite(d)||!std::isfinite(A)||!std::isfinite(B)||!std::isfinite(radial(-1))||!std::isfinite(radial(1)))throw std::invalid_argument("hinge coordinates exceed numeric range");
    std::vector<double> knots{-1,1};if(A!=0){double cut=-B/(2*A);if(cut>-1&&cut<1)knots.insert(knots.begin()+1,cut);}
    double near=radial(knots[0]),far=near;for(double c:knots){near=std::min(near,radial(c));far=std::max(far,radial(c));}
    const double goal=std::clamp(d,near,far),tol=64*std::numeric_limits<double>::epsilon()*far;
    std::vector<double> roots;
    auto take=[&](double c){if(roots.empty()||std::abs(roots.back()-c)>1e-12)roots.push_back(c);};
    for(std::size_t i=1;i<knots.size();++i){
        double lo=knots[i-1],hi=knots[i],r0=radial(lo),r1=radial(hi);
        if(std::abs(r0-goal)<=tol)take(lo);
        if(goal>std::min(r0,r1)+tol&&goal<std::max(r0,r1)-tol){
            for(int j=0;j<64;++j){double mid=(lo+hi)*.5;if((radial(mid)<goal)==(r0<r1))lo=mid;else hi=mid;}
            take((lo+hi)*.5);
        }
        if(std::abs(r1-goal)<=tol)take(knots[i]);
    }
    if(roots.empty())throw std::runtime_error("no bounded hinge solution");
    const double pi=std::acos(-1.),branch=side*((det*sx*sy<0)?-1:1);
    auto closest=[&](double t,double prev){return prev+std::remainder(t-prev,2*pi);};
    double E=0,S=0,best=std::numeric_limits<double>::infinity();
    for(double c:roots){
        double e=closest(branch*std::acos(std::clamp(c,-1.,1.)),oldE);
        V2 v{sx*(a+b*c),sy*b*std::sin(e)};double shoulder=oldS;
        if(d>tol&&glm::length(v)>tol)shoulder=closest(std::atan2(target.y,target.x)-std::atan2(v.y,v.x),oldS);
        double dist=std::hypot(e-oldE,shoulder-oldS);
        if(dist<best){best=dist;E=e;S=shoulder;}
    }
    auto rot=[S](V2 v){return V2{std::cos(S)*v.x-std::sin(S)*v.y,std::sin(S)*v.x+std::cos(S)*v.y};};
    auto toWorld=[&](V2 local){return tr+x*local.x+y*local.y;};
    V2 joint=toWorld(o+rot({sx*a,0})),tip=toWorld(o+rot({sx*(a+b*std::cos(E)),sy*b*std::sin(E)}));
    return {joint,tip,S,E,glm::distance(tip,world),near,far,d>=near-tol&&d<=far+tol,static_cast<unsigned>(roots.size())};
}
}
