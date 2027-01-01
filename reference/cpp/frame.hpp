#pragma once
#include "time.hpp"
#include <atomic>
#include <map>
#include <stdexcept>
#include <utility>

namespace anim {
enum class Playback { Loop, Once, PingPong };
class FrameSampler {
    std::vector<Time> ends;
    unsigned count=0, rate=0;
    FrameSampler() = default;
public:
    explicit FrameSampler(const std::vector<Time>& durations);
    static FrameSampler fixed(unsigned frames, unsigned fps);
    std::size_t sample(Time t, Playback mode = Playback::Loop) const;
};
struct Point { double x, y; };
struct Atlas {
    int x,y,w,h,sourceW,sourceH,trimX,trimY;
    Point pivot;
    bool clockwise;
    Point local(Point packed) const; // continuous pixel edge coordinates
};
struct RGBA {
    std::uint8_t r=0,g=0,b=0,a=0;
    static RGBA premultiply(RGBA straight);
    RGBA over(RGBA dst) const;
    bool operator==(RGBA p) const { return r==p.r && g==p.g && b==p.b && a==p.a; }
};
using Pixels = std::vector<RGBA>;
enum class Dispose { Keep, Background, Previous };
struct Patch {
    int x,y,w,h;
    bool blend;
    Dispose dispose;
    Pixels pixels;
};
struct CachePlanner {
    std::size_t canvasBytes, minimum, checkpoints;
    CachePlanner(int width, int height, std::size_t budget, std::size_t reserved=0);
};
class CanvasCompositor {
    int width, height;
    CachePlanner plan;
    std::map<std::size_t,Pixels> checkpoints;
public:
    CanvasCompositor(int w, int h, std::size_t budget, std::size_t reserved=0)
        : width(w), height(h), plan(w,h,budget,reserved) {}
    void reset() { checkpoints.clear(); }
    template<class Decode>
    Pixels seek(std::size_t target, Decode decode) {
        if (target == SIZE_MAX) throw std::out_of_range("frame index");
        std::size_t next = 0;
        Pixels base;
        auto it = checkpoints.upper_bound(target);
        if (it != checkpoints.begin()) {
            --it;
            next = it->first;
            base = it->second;
        } else base.resize(plan.canvasBytes/sizeof(RGBA));
        for (;; ++next) {
            auto patch = decode(next);
            auto display = base;
            composite(display,patch);
            if (next==target) return display;
            if (patch.dispose != Dispose::Previous) {
                if (patch.dispose == Dispose::Background) clear(display,patch);
                base.swap(display);
            }
            if (plan.checkpoints) {
                if (checkpoints.size() >= plan.checkpoints) checkpoints.erase(checkpoints.begin());
                checkpoints[next+1] = base;
            }
        }
    }
private:
    void composite(Pixels&,const Patch&) const;
    void clear(Pixels&,const Patch&) const;
};
struct FramePresentation { std::size_t frame; Pixels pixels; Hits events; };
class EventfulFrames {
    FrameSampler sampler;
    Timeline timeline;
    CanvasCompositor canvas;
    EventCursor cursor;
    static Time duration(const std::vector<Time>& durations) {
        Time total=0;for(auto t:durations){if(t<=0 || t>INT64_MAX-total)throw std::invalid_argument("invalid frame duration");total+=t;}return total;
    }
public:
    EventfulFrames(const std::vector<Time>& durations,std::vector<Time> marks,int width,int height,std::size_t budget)
        : sampler(durations),timeline(duration(durations),std::move(marks)),canvas(width,height,budget){}
    // Rebuilding hidden intermediate delta frames must not duplicate or suppress logical-time events.
    // Decoder belongs to the same immutable asset; use a fresh player for a replacement asset.
    template<class Decode> FramePresentation present(Time t,bool silentSeek,Decode decode) {
        auto idx=sampler.sample(t);auto pixels=canvas.seek(idx,decode);
        Hits hits;if(silentSeek)cursor.seek(t);else hits=cursor.advance(timeline,t);
        return {idx,std::move(pixels),std::move(hits)};
    }
};
class UploadGeneration {
    std::atomic<std::uint64_t> current{0};
public:
    std::uint64_t replace() { return ++current; }
    bool accepts(std::uint64_t token) const { return token==current.load(); }
};
using Bytes = std::vector<std::uint8_t>;
Patch decodePng(const Bytes& data);
class WebPAdapter {
    Bytes data;
    void* demux;
public:
    explicit WebPAdapter(Bytes encoded);
    ~WebPAdapter();
    WebPAdapter(const WebPAdapter&)=delete;
    WebPAdapter& operator=(const WebPAdapter&)=delete;
    int width() const;
    int height() const;
    int count() const;
    Patch decode(std::size_t index, Time* durationUs=nullptr) const;
};
}
