#pragma once
#include "frame.hpp"
#include <array>
namespace anim {
struct CurveSampler {
    static double ease(double t,Point a,Point b);
    static double hermite(double u,double h,double p0,double p1,double m0,double m1);
    static double track(Time t,const std::vector<Time>& times,const std::vector<double>& values);
};
class ArcLengthLUT {
    using Path=std::array<Point,4>;
    struct Entry {double distance,u;};
    Path path;
    std::vector<Entry> table;
    Point point(double u) const;
    void split(double a,double b,int depth);
public:
    explicit ArcLengthLUT(Path control);
    double length() const {return table.back().distance;}
    Point sample(double progress) const;
};
}
