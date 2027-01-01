#include "affine2.hpp"
#include <cmath>
#include <stdexcept>
#include <algorithm>
namespace anim {
namespace {
constexpr double tau=6.283185307179586;
V2 axis(double a){return {std::cos(a),std::sin(a)};}
V2 ortho(V2 a){return {-a.y,a.x};}
bool finite(V2 p){return std::isfinite(p.x)&&std::isfinite(p.y);}
struct QR {double a,sx,sy,shear;};
std::optional<QR> qr(const Affine2& m){
    if(!finite(m.x)||!finite(m.y)||!finite(m.t))return {};
    double s=glm::length(m.x),n=glm::length(m.y);if(!(s>1e-12&&n>1e-12)||std::abs(m.det())<=1e-10*s*n)return {};
    V2 u=m.x/s;return QR{std::atan2(u.y,u.x),s,glm::dot(ortho(u),m.y),glm::dot(u,m.y)};
}
Affine2 matrix(QR q,V2 t){auto u=axis(q.a);return {q.sx*u,q.shear*u+q.sy*ortho(u),t};}
double add(double a,double b,double mix){return a+mix*(b-a);}
double angular(double d){return std::remainder(d,tau);}
}
Affine2 Affine2::axes(V2 t,double r,double a,double b,V2 s){return {s.x*axis(r+a),s.y*ortho(axis(r+b)),t};}
std::optional<Affine2> Affine2::inverse(double e)const{
    double d=det(),norm=glm::length(x)*glm::length(y);
    if(!finite(x)||!finite(y)||!finite(t)||!std::isfinite(norm)||norm<=1e-24||std::abs(d)<=e*norm)return {};
    Affine2 inv{{y.y/d,-x.y/d},{-y.x/d,x.x/d},{0,0}};inv.t=-inv.vector(t);return inv;
}
Affine2 inherit2(const Affine2& p,const Affine2& l,PlaneInheritance mode){
    if(mode==PlaneInheritance::Full)return p.thenLocal(l);
    auto position=p.point(l.t);
    if(mode==PlaneInheritance::ParentPosition)return {l.x,l.y,position};
    auto q=qr(p);if(!q)throw std::invalid_argument("degenerate inherited axes");
    V2 u=axis(q->a),v=ortho(u);if(mode==PlaneInheritance::OrthoWithMirror&&q->sy<0)v=-v;
    Affine2 oriented{u,v,{0,0}};return {oriented.vector(l.x),oriented.vector(l.y),position};
}
Applied2 apply2(const Constraint2& c,const std::string& id,const Affine2& b,const Affine2& p,
                const Affine2& t,const Affine2& rest,const Affine2& tp,const Applied2& last){
    for(double w:{c.weight.move,c.weight.angle,c.weight.scale,c.weight.shear})
        if(!std::isfinite(w)||w<0||w>1)throw std::invalid_argument("constraint mix outside [0,1]");
    if(!finite(c.localOffset)||!std::isfinite(c.rotationOffset))throw std::invalid_argument("invalid offset");
    auto invalid=[&](){auto out=last;out.valid=false;out.diagnostic=id+": singular or nonfinite affine basis (held)";return out;};
    const auto world=p.thenLocal(b);
    if(c.weight.move==0&&c.weight.angle==0&&c.weight.scale==0&&c.weight.shear==0)return {b,world,true,{}};
    auto current=c.inWorld?world:b,target=c.inWorld?tp.thenLocal(t):t,reference=c.inWorld?tp.thenLocal(rest):rest;
    auto a=qr(current),v=qr(target),r=qr(reference);if(!a||!v||(c.relative&&!r))return invalid();
    QR result=*a;V2 dest=target.point(c.localOffset);
    const double rot=c.relative?angular(v->a-r->a)+c.rotationOffset:angular(v->a+c.rotationOffset-a->a);
    result.a+=c.weight.angle*(rot+tau*c.extraTurns);
    const double sx=c.relative?a->sx*v->sx/r->sx:v->sx,sy=c.relative?a->sy*v->sy/r->sy:v->sy;
    result.sx=add(a->sx,sx,c.weight.scale);result.sy=add(a->sy,sy,c.weight.scale);
    result.shear=add(a->shear,c.relative?a->shear+v->shear-r->shear:v->shear,c.weight.shear);
    if(c.relative)dest=current.t+(dest-reference.t);
    auto value=matrix(result,glm::mix(current.t,dest,c.weight.move));
    if(!qr(value))return invalid();
    if(!c.inWorld)return {value,p.thenLocal(value),true,{}};
    auto inv=p.inverse();if(!inv)return invalid();return {inv->thenLocal(value),value,true,{}};
}
}
