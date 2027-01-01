#include "frame.hpp"
#include <iostream>
#include <string>
int main(int argc, char** argv) try {
    if (argc!=14) {
        std::cerr<<"atlas_inspect x y w h sourceW sourceH trimX trimY pivotX pivotY clockwise packedX packedY\n";
        return 2;
    }
    anim::Atlas a{std::stoi(argv[1]),std::stoi(argv[2]),std::stoi(argv[3]),std::stoi(argv[4]),
                  std::stoi(argv[5]),std::stoi(argv[6]),std::stoi(argv[7]),std::stoi(argv[8]),
                  {std::stod(argv[9]),std::stod(argv[10])},std::stoi(argv[11])!=0};
    auto p=a.local({std::stod(argv[12]),std::stod(argv[13])});
    std::cout<<p.x<<" "<<p.y<<"\n";
} catch (const std::exception& e) { std::cerr<<e.what()<<"\n"; return 2; }
