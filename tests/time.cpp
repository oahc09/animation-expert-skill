#include "time.hpp"
#include <stdexcept>
#include <iostream>
#include <string>
using namespace anim;
#define CHECK(x) if (!(x)) throw std::runtime_error(#x)
int main(int argc, char** argv) {
    if (argc >= 4) {
        std::vector<Time> marks;
        for (int i = 4; i < argc; ++i) marks.push_back(std::stoll(argv[i]));
        Timeline input(std::stoll(argv[1]), marks);
        auto hits = input.events(std::stoll(argv[2]), std::stoll(argv[3]));
        if (hits.merged()) return 2;
        for (auto time : hits.times) std::cout << time << ' ';
        return 0;
    }
    Timeline t(100000,{20000,80000});
    CHECK(t.map(-1).loop == -1 && t.map(-1).local == 99999);
    CHECK(t.pingPong(-10)==10 && t.pingPong(100000)==100000);
    Timeline z(10,{0});
    CHECK(z.events(-10,10).times == std::vector<Time>({0,10}));
    CHECK(z.events(10,-10).times == std::vector<Time>({0,-10}));
    auto huge = Timeline(1,{0}).events(INT64_MIN,INT64_MAX,2);
    CHECK(huge.total == UINT64_MAX && huge.merged() && huge.times[1]==INT64_MIN+2);
    try { Timeline bad(0); return 1; } catch (const std::invalid_argument&) {}
    Clock c;
    EventCursor cursor;
    c.speed(10000,0);
    CHECK(cursor.advance(t,c.at(300000)).total==0);
    c.seek(300000,250000);
    cursor.seek(c.at(300000));
    c.speed(300000,-1);
    CHECK(cursor.advance(t,c.at(330000)).total==1);
    for (Time hz : {60,90,120}) {
        Clock clock;
        EventCursor e;
        std::uint64_t count=0;
        for (Time i=1;i<=3600*hz;++i) {
            auto now = i*1000000/hz;
            count += e.advance(t,clock.at(now)).total;
        }
        CHECK(count == 72000);
        std::cout << hz << " Hz: " << count << " events\n";
    }
}
