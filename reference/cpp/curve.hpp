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
    double parameter(double progress) const;
    Point sample(double progress) const;
    Point derivative(double u) const;
};
struct PathFrame2D {Point position,tangent; std::size_t segment; bool usedPreviousTangent;};
class PathSampler {
    using Cubic=std::array<Point,4>;
    std::vector<Cubic> controls;
    std::vector<ArcLengthLUT> curves;
    std::vector<double> ends;
    std::vector<std::size_t> ids;
    bool closed;
    std::uint64_t currentRevision=0;
public:
    PathSampler(const std::vector<Cubic>& authored,bool loop);
    // Exact same controls, including in-place modifications, keep their generation.
    void replace(const std::vector<Cubic>& authored,bool loop);
    double length() const {return ends.back();}
    std::uint64_t revision() const {return currentRevision;}
    PathFrame2D at(double distance,Point previous={1,0}) const;
    std::vector<PathFrame2D> chain(double offset,const std::vector<double>& restLengths,
                                   double stretch=1,Point previous={1,0}) const;
};
}
