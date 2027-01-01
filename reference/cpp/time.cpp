#include "time.hpp"
#include <algorithm>
#include <cmath>
#include <limits>
#include <stdexcept>

namespace anim {
Timeline::Timeline(Time d, std::vector<Time> m) : duration(d), marks(std::move(m)) {
    if (d <= 0) throw std::invalid_argument("duration must be positive");
    std::sort(marks.begin(), marks.end());
    if (!marks.empty() && (marks.front() < 0 || marks.back() >= d))
        throw std::invalid_argument("event outside [0,duration)");
}
Phase Timeline::map(Time t) const {
    auto q = t / duration, r = t % duration;
    return r < 0 ? Phase{q - 1, r + duration} : Phase{q, r};
}
Time Timeline::pingPong(Time t) const {
    auto p = map(t);
    return p.loop % 2 ? duration - p.local : p.local;
}
Hits Timeline::events(Time from, Time to, std::size_t limit) const {
    Hits out;
    if (from == to || marks.empty()) return out;
    const bool forward = from < to;
    const auto a = map(std::min(from,to)), b = map(std::max(from,to));
    // Difference of ranks. upper_bound for (a,b], lower_bound for [a,b).
    auto rank = [&](Time t) {
        return static_cast<std::uint64_t>((forward ?
            std::upper_bound(marks.begin(),marks.end(),t) :
            std::lower_bound(marks.begin(),marks.end(),t)) - marks.begin());
    };
    auto first = rank(a.local), end = rank(b.local);
    auto cycles = std::uint64_t(b.loop) - std::uint64_t(a.loop);
    if (!cycles) out.total = end - first;
    else {
        auto edges = marks.size() - first + end;
        if (cycles - 1 > (UINT64_MAX - edges) / marks.size())
            throw std::overflow_error("event count");
        out.total = (cycles - 1) * marks.size() + edges;
    }
    auto i = forward ? first : end;
    auto local = forward ? a.local : b.local;
    auto t = from;
    while (out.times.size() < std::min<std::uint64_t>(limit,out.total)) {
        if (forward) {
            if (i == marks.size()) { t += duration - local; local = 0; i = 0; }
            t += marks[i] - local;
            local = marks[i++];
        } else {
            if (!i) { t -= local; local = duration; i = marks.size(); }
            t -= local - marks[--i];
            local = marks[i];
        }
        out.times.push_back(t);
    }
    return out;
}
Time Clock::at(Time now) const {
    if (now < anchor) throw std::invalid_argument("clock moved backwards");
    const auto delta = std::round((std::uint64_t(now)-std::uint64_t(anchor))*rate);
    if (delta < -0x1p63 || delta >= 0x1p63) throw std::overflow_error("clock delta");
    auto dt = static_cast<Time>(delta);
    if ((dt > 0 && position > INT64_MAX-dt) || (dt < 0 && position < INT64_MIN-dt))
        throw std::overflow_error("clock position");
    return position + dt;
}
void Clock::speed(Time now, double value) {
    if (!std::isfinite(value)) throw std::invalid_argument("invalid speed");
    seek(now, at(now));
    rate = value;
}
void Clock::seek(Time now, Time target) {
    if (now < anchor) throw std::invalid_argument("clock moved backwards");
    anchor = now;
    position = target;
}
}
