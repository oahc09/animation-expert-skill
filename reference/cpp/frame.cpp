#include "frame.hpp"
#include <algorithm>
#include <cmath>
#include <string>

namespace anim {
FrameSampler::FrameSampler(const std::vector<Time>& durations) {
    Time sum=0;
    for (Time d: durations) {
        if (d<=0 || d>INT64_MAX-sum) throw std::invalid_argument("invalid frame duration");
        ends.push_back(sum+=d);
    }
    if (ends.empty()) throw std::invalid_argument("empty sequence");
}
FrameSampler FrameSampler::fixed(unsigned frames, unsigned fps) {
    if (!fps || fps>1000000 || !frames) throw std::invalid_argument("invalid fixed rate");
    FrameSampler s;
    s.count=frames;
    s.rate=fps;
    return s;
}
std::size_t FrameSampler::sample(Time t, Playback mode) const {
    if (rate) {
        // Split whole seconds before scaling to avoid overflow and cumulative rounding.
        auto fraction=Timeline(1000000).map((t%1000000)*rate);
        Time frame=(t/1000000)*rate+fraction.loop;
        if (mode==Playback::Once) return std::clamp<Time>(frame,0,count-1);
        auto p=Timeline(count).map(frame);
        if (mode==Playback::PingPong && p.loop%2)
            return std::min<Time>(count-1,count-p.local-(fraction.local!=0));
        return p.local;
    }
    const auto duration=ends.back();
    if (mode==Playback::Loop) t=Timeline(duration).map(t).local;
    if (mode==Playback::PingPong) t=Timeline(duration).pingPong(t);
    if (t>=duration) return ends.size()-1;
    return std::upper_bound(ends.begin(),ends.end(),t)-ends.begin();
}
Point Atlas::local(Point packed) const {
    const auto u=packed.x-x, v=packed.y-y;
    if (!(u>=0 && u<=w && v>=0 && v<=h && w>0 && h>0 && trimX>=0 && trimY>=0 &&
          sourceW>0 && sourceH>0 && sourceW-trimX>= (clockwise?h:w) && sourceH-trimY>= (clockwise?w:h) &&
          std::isfinite(pivot.x) && std::isfinite(pivot.y)))
        throw std::invalid_argument("invalid atlas rectangle or point");
    return {(clockwise?v:u)+trimX-pivot.x,(clockwise?w-u:v)+trimY-pivot.y};
}

static std::uint8_t scale(unsigned c, unsigned a) { return (c*a+127)/255; }
RGBA RGBA::premultiply(RGBA p) {
    return {scale(p.r,p.a),scale(p.g,p.a),scale(p.b,p.a),p.a};
}
RGBA RGBA::over(RGBA p) const {
    auto mix=[&](int src,int dst){return std::uint8_t(src+scale(dst,255-a));};
    return {mix(r,p.r),mix(g,p.g),mix(b,p.b),mix(a,p.a)};
}
CachePlanner::CachePlanner(int w,int h,std::size_t budget,std::size_t reserved) {
    if (w<=0 || h<=0 || std::size_t(w)>(SIZE_MAX-reserved)/3/sizeof(RGBA)/h)
        throw std::invalid_argument("invalid canvas size");
    canvasBytes=std::size_t(w)*h*sizeof(RGBA);
    minimum=reserved+3*canvasBytes; // disposed, display, largest patch
    if (minimum>budget) throw std::length_error("need "+std::to_string(minimum)+" bytes");
    checkpoints=(budget-minimum)/canvasBytes;
}
void CanvasCompositor::composite(Pixels& canvas,const Patch& p) const {
    if (p.x<0 || p.y<0 || p.w<=0 || p.h<=0 || p.x>width-p.w || p.y>height-p.h ||
        p.pixels.size()!=std::size_t(p.w)*p.h) throw std::invalid_argument("invalid patch");
    for (int y=0; y<p.h; ++y)
        for (int x=0; x<p.w; ++x) {
            auto& dst=canvas[std::size_t(y+p.y)*width+x+p.x];
            auto src=p.pixels[std::size_t(y)*p.w+x];
            dst=p.blend?src.over(dst):src;
        }
}
void CanvasCompositor::clear(Pixels& canvas,const Patch& p) const {
    for (int y=0; y<p.h; ++y)
        std::fill_n(canvas.begin()+std::size_t(y+p.y)*width+p.x,p.w,RGBA{});
}
}
