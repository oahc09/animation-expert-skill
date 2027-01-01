#pragma once
#include <cstdint>
#include <vector>

namespace anim {
using Time = std::int64_t;
struct Phase { Time loop, local; };
struct Hits {
    std::vector<Time> times;
    std::uint64_t total = 0;
    bool merged() const { return total > times.size(); }
};
class Timeline {
    Time duration;
    std::vector<Time> marks;
public:
    explicit Timeline(Time duration, std::vector<Time> marks = {});
    Phase map(Time t) const;
    Time pingPong(Time t) const;
    Hits events(Time from, Time to, std::size_t limit = 256) const;
};
class Clock {
    Time anchor, position;
    double rate = 1;
public:
    explicit Clock(Time start = 0) : anchor(start), position(0) {}
    Time at(Time now) const;
    void speed(Time now, double value);
    void seek(Time now, Time target);
};
class EventCursor {
    Time last;
public:
    explicit EventCursor(Time t = 0) : last(t) {}
    void seek(Time t) { last = t; }
    Hits advance(const Timeline& track, Time t) {
        auto result = track.events(last, t);
        last = t;
        return result;
    }
};
}
