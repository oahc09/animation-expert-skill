#include "dynamics.hpp"
#include <algorithm>
#include <chrono>
#include <cmath>
#include <stdexcept>

namespace anim {
void Spring1D::advance(double target,double t) {
    if(!(omega>0 && zeta>=0 && t>=0 && std::isfinite(t) && std::isfinite(target) &&
         std::isfinite(omega) && std::isfinite(zeta))) throw std::invalid_argument("spring parameters");
    if(!t) return;
    const double a=zeta*omega,y=x-target;
    double c,s;
    if(zeta>1) {
        // Avoid overflow in exp(-at)*cosh(bt) and cancellation in a-b.
        double b=omega*std::sqrt((zeta-1)*(zeta+1));
        double slow=std::exp(-omega*omega/(a+b)*t);
        c=slow*(1+std::exp(-2*b*t))/2;
        s=slow*(-std::expm1(-2*b*t))/(2*b);
    } else {
        double b=omega*std::sqrt((1-zeta)*(1+zeta)), decay=std::exp(-a*t);
        c=decay*std::cos(b*t);
        s=decay*(b==0?t:std::sin(b*t)/b);
    }
    auto next=target+y*c+(v+a*y)*s;
    auto speed=v*c-(a*v+omega*omega*y)*s;
    if(!std::isfinite(next)||!std::isfinite(speed)) throw std::overflow_error("spring result");
    x=next; v=speed;
}
EarChain::EarChain(double segment,double c):rest(segment),compliance(c) {
    if(!(segment>0 && c>=0 && std::isfinite(segment) && std::isfinite(c)))
        throw std::invalid_argument("chain parameters");
    for(std::size_t i=0;i<current.size();++i) {
        previous[i]=current[i]=V2(0,-segment*i);
        velocity[i]=V2(0);
    }
}
void EarChain::step(V2 acceleration,double h,int iterations) {
    if(!(h>0 && h<=.1 && iterations>0 && std::isfinite(acceleration.x) && std::isfinite(acceleration.y)))
        throw std::invalid_argument("invalid substep");
    // Commit the whole constrained step only after every link is finite.
    Points next=current,speeds=velocity;
    std::array<double,5> lambda{};
    const double alpha=compliance/(h*h);
    for(int i=1;i<=5;++i) next[i]+=velocity[i]*h+acceleration*h*h;
    for(int it=0;it<iterations;++it) for(int i=1;i<=5;++i) {
        V2 delta=next[i]-next[i-1];
        double len=glm::length(delta);
        V2 n=len>1e-12?delta/len:V2(0,-1);
        double left=i==1?0:1;
        double dl=(rest-len-alpha*lambda[i-1])/(1+left+alpha);
        if(!std::isfinite(dl)) throw std::overflow_error("nonfinite constraint link "+std::to_string(i));
        lambda[i-1]+=dl;
        next[i-1]-=left*dl*n;
        next[i]+=dl*n;
    }
    for(int i=1;i<=5;++i) {
        speeds[i]=(next[i]-current[i])*(std::exp(-1.5*h)/h);
        if(!std::isfinite(speeds[i].x) || !std::isfinite(speeds[i].y))
            throw std::overflow_error("nonfinite velocity link "+std::to_string(i));
    }
    previous=current;
    current=next;
    velocity=speeds;
}
EarChain::Points EarChain::display(double alpha) const {
    auto result=current;
    for(int i=1;i<=5;++i) result[i]=glm::mix(previous[i],current[i],std::clamp(alpha,0.,1.));
    return result;
}
double EarChain::stretch() const {
    double worst=0;
    for(int i=1;i<=5;++i)
        worst=std::max(worst,std::abs(glm::distance(current[i],current[i-1])/rest-1));
    return worst;
}
InputReplay::InputReplay(std::vector<InputSample> recording,std::uint32_t seed,bool sensorAvailable)
    :inputs(std::move(recording)),random(seed),sensor(sensorAvailable) {
    Time prev=0;
    for(auto& s:inputs) {
        if(s.at<prev || !(s.confidence>=0 && s.confidence<=1 && s.strength>=0 &&
           std::isfinite(s.strength) && std::isfinite(glm::length(s.direction))))
            throw std::invalid_argument("invalid input sample");
        prev=s.at;
    }
    for(int i=0;i<12;++i) {
        double x=double(random())/4294967296.;
        seeds.emplace_back(x,double(random())/4294967296.);
    }
}
void InputReplay::step(Time at,bool physics) {
    while(cursor<inputs.size() && inputs[cursor].at<=at) {
        auto& s=inputs[cursor++];
        if(!sensor && !s.drag) continue;
        lastSample=s.at;
        stale=false;
        double strength=std::min(1.,s.strength)*s.confidence;
        bool enabled=strength>=(active?.08:.12) && glm::length(s.direction)>1e-9;
        if(enabled!=active) events.push_back(std::to_string(at)+(enabled?":wind":":calm"));
        active=enabled;
        target=enabled?glm::normalize(s.direction).x*strength:0;
    }
    if(!stale && at-lastSample>=500000) {
        target=0; stale=true; active=false;
        events.push_back(std::to_string(at)+":return");
    }
    if(physics) {
        filtered+=(target-filtered)*(1-std::exp(-12./120));
        follow.advance(.35*filtered,1./120);
        using Clock=std::chrono::steady_clock;
        auto start=profileConstraints?Clock::now():Clock::time_point{};
        chain.step({8*filtered,-9.81});
        if(profileConstraints)
            constraintNs+=std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-start).count();
    }
    if(at%3000000==2000000) events.push_back(std::to_string(at)+":blink");
}
Behavior InputReplay::advance(Time now,bool secondary) {
    if(now<last) throw std::invalid_argument("restore checkpoint before reverse playback");
    last=now;
    auto end=(now/1000000)*120+(now%1000000)*120/1000000;
    // Skip idle spans in the older portion of a long pause. Preserve the
    // same input, timeout and blink order as an uninterrupted replay.
    auto tickAt=[](Time t){return (t/120)*1000000+((t%120)*1000000+119)/120;};
    auto firstTick=[](Time us){
        if(!us) return Time(0);
        --us;
        return (us/1000000)*120+((us%1000000)*120)/1000000+1;
    };
    if(end-ticks>240) {
        auto until=end-240;
        dropped+=until-ticks;
        while(ticks<until) {
            Time blink=ticks/360*360+240;
            if(blink<=ticks) blink+=360;
            Time next=blink;
            if(cursor<inputs.size()) next=std::min(next,firstTick(inputs[cursor].at));
            if(!stale) next=std::min(next,firstTick(lastSample)+60);
            next=std::max(next,ticks+1);
            if(next>until) {ticks=until;break;}
            ticks=next;
            step(tickAt(ticks),false);
        }
    }
    while(ticks<end) {
        ++ticks;
        step(tickAt(ticks),true);
    }
    Behavior b;
    b.materialSeconds=now/1e6;
    b.breath=.02*std::sin(b.materialSeconds*glm::radians(180.));
    b.blink=now%3000000>=2000000 && now%3000000<2120000;
    b.wind=filtered;
    b.head=follow.x;
    b.ear=secondary?chain.display(double((now%1000000)*120%1000000)/1e6):EarChain().points();
    if(secondary) for(auto p:seeds) {
        auto x=p.x+b.materialSeconds*.15+filtered*.2;
        b.particles.emplace_back(x-std::floor(x),p.y);
    }
    return b;
}
}
