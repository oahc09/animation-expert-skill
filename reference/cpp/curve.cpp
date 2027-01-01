#include "curve.hpp"
#include <algorithm>
#include <cmath>
#include <string>

namespace anim {
static double cubic(double t,double a,double b,double c,double d) {
    double v=1-t;
    return v*v*v*a+3*v*v*t*b+3*v*t*t*c+t*t*t*d;
}
static double unit(double t) {
    if (!std::isfinite(t)) throw std::invalid_argument("invalid time");
    return std::clamp(t,0.,1.);
}
double CurveSampler::ease(double t,Point a,Point b) {
    if (!(a.x>=0 && a.x<=1 && b.x>=0 && b.x<=1 && std::isfinite(a.y) && std::isfinite(b.y)))
        throw std::invalid_argument("invalid control point");
    t=unit(t);
    if (t==0 || t==1) return t;
    double lo=0,hi=1,u=t;
    for(int i=0;i<60;++i) {
        double error=cubic(u,0,a.x,b.x,1)-t;
        if (error==0 || hi-lo<1e-13) break;
        if (error<0) lo=u; else hi=u;
        double v=1-u;
        double dx=3*(v*v*a.x+2*v*u*(b.x-a.x)+u*u*(1-b.x));
        double candidate=(dx>1e-10 && i<10)?u-error/dx:lo;
        u=(candidate>lo && candidate<hi)?candidate:(lo+hi)/2;
    }
    return cubic(u,0,a.y,b.y,1);
}
double CurveSampler::hermite(double u,double h,double p0,double p1,double m0,double m1) {
    if (!(h>0 && std::isfinite(h))) throw std::invalid_argument("invalid duration");
    u=unit(u);
    double v=1-u;
    return v*v*(1+2*u)*p0+v*v*u*h*m0+u*u*(3-2*u)*p1-u*u*v*h*m1;
}
double CurveSampler::track(Time t,const std::vector<Time>& times,const std::vector<double>& values) {
    if (times.empty() || times.size()!=values.size()) throw std::invalid_argument("track length");
    for(std::size_t i=1;i<times.size();++i)
        if(times[i]<=times[i-1]) throw std::invalid_argument("time collision at "+std::to_string(i));
    if(t<=times.front()) return values.front();
    if(t>=times.back()) return values.back();
    auto i=std::upper_bound(times.begin(),times.end(),t)-times.begin();
    auto u=double(std::uint64_t(t)-times[i-1])/double(std::uint64_t(times[i])-times[i-1]);
    return values[i-1]*(1-u)+values[i]*u;
}
Point ArcLengthLUT::point(double u) const {
    return {cubic(u,path[0].x,path[1].x,path[2].x,path[3].x),
            cubic(u,path[0].y,path[1].y,path[2].y,path[3].y)};
}
static double distance(Point a,Point b) {return std::hypot(a.x-b.x,a.y-b.y);}
ArcLengthLUT::ArcLengthLUT(Path control):path(control),table{{0,0}} {
    for(auto p:path) if (!std::isfinite(p.x)||!std::isfinite(p.y))
        throw std::invalid_argument("invalid path");
    split(0,1,0);
    if (!(length()>0 && std::isfinite(length()))) throw std::invalid_argument("degenerate path");
}
void ArcLengthLUT::split(double a,double b,int depth) {
    auto p=point(a), q=point(b), m=point((a+b)/2);
    double chord=distance(p,q);
    double deviation=distance(m,{(p.x+q.x)/2,(p.y+q.y)/2});
    // Also refine straight paths whose parameter speed varies.
    if (depth<16 && (depth<3 || deviation>0.001*chord)) {
        split(a,(a+b)/2,depth+1);
        split((a+b)/2,b,depth+1);
    } else if (chord>0) table.push_back({length()+chord,b});
}
Point ArcLengthLUT::sample(double progress) const {
    double s=unit(progress)*length();
    if (s==0) return path.front();
    if (s>=length()) return path.back();
    auto hi=std::lower_bound(table.begin(),table.end(),s,
        [](const Entry& e,double d){return e.distance<d;});
    auto lo=hi-1;
    return point(lo->u+(hi->u-lo->u)*(s-lo->distance)/(hi->distance-lo->distance));
}
}
