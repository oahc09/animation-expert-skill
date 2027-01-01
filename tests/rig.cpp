#include "rig_checks.hpp"
#include <glm/gtc/matrix_transform.hpp>
#include <limits>
using namespace anim;

void arm(const std::string& path) {
    const std::string unsupported=R"({"version":99})";
    rejects([&]{Rig2D::parse(unsupported);},"rig.version=99 expected 1");
    CHECK(unsupported==R"({"version":99})");
    auto arm=Rig2D::parse(readFile(path+"/arm.json"));
    CHECK(arm.bones.order==Order({1,0}) && arm.constraints.front()=="reach");
    CHECK(glm::distance(V3(arm.world[0][3]),V3(10,23,0))<1e-10);
    auto rest=arm.bones.rest;
    rest[1].s.x=-1;
    arm.update(rest);
    CHECK(glm::distance(V3(arm.world[0][3]),V3(10,17,0))<1e-10);
    auto before=arm.world;
    arm.layers.change("hand","mitten");
    auto list=arm.layers.draw();
    CHECK(list.size()==2 && list[0].id=="body" && list[1].attachment=="mitten" && arm.world==before);
    arm.layers.slots[1].visible=false;
    CHECK(arm.layers.draw().size()==1);
    auto plain=Mesh2D::vertex(arm.world,1,V2(6,0),V2(2,0),{});
    CHECK(glm::distance(plain,V2(10,18))<1e-10);
    auto weighted=Mesh2D::vertex(arm.world,1,V2(0),std::nullopt,
        {{1,{1,0},{1,0},.5},{0,{0,0},{1,0},.5}});
    CHECK(glm::distance(weighted,V2(10,17))<1e-10);
    rejects([]{sortDependencies({"a","b","c"},{{1},{2},{0}});},"a -> b -> c -> a");
    std::cout<<"2D pivot (10,23), reflected (10,17), layers and deformation OK\n";
}
Mat shift(double x,double y=0){return glm::translate(Mat(1),V3(x,y,0));}
void skin() {
    auto p=V3(1,0,0);
    auto pal=SkinCPU::palette({{1,0},{shift(-3),shift(2)}},{shift(3),shift(8)},shift(5));
    CHECK(pal[0]==Mat(1) && pal[1]==Mat(1));
    auto full=SkinCPU::vertex(p,{shift(2),shift(0,2)},{{0,.5},{1,.5}},0);
    CHECK(full.full==V3(2,1,0));
    auto mirror=glm::scale(Mat(1),V3(-1,2,1));
    CHECK(SkinCPU::vertex(p,{mirror},{{0,1}},0).full==V3(-1,0,0));
    auto n=SkinCPU::normal(mirror,{1,1,0});
    CHECK(std::abs(glm::dot(n,V3(mirror*V4(1,-1,0,0))))<1e-12);
    auto trunc=SkinCPU::vertex(p,{shift(0),shift(0),shift(0),shift(0),shift(5)},
                               {{0,.2},{1,.2},{2,.2},{3,.2},{4,.2}},.01);
    CHECK(trunc.cpuFallback && trunc.selected==trunc.full && std::abs(trunc.truncationError-1)<1e-12);
    rejects([&]{SkinCPU::vertex(p,pal,{{0,0}},1);},"zero");
    rejects([&]{SkinCPU::vertex(p,pal,{{0,std::numeric_limits<double>::quiet_NaN()}},1);},"invalid weight");
    rejects([&]{SkinCPU::normal(Mat(0),p);},"singular");
    auto turn=glm::rotate(Mat(1),glm::radians(90.),V3(0,0,1));
    auto twist=SkinCPU::vertex(p,{turn,glm::inverse(turn)},{{0,.5},{1,.5}},0);
    CHECK(glm::length(twist.full)<1e-12);
    std::cout<<"truncation error="<<trunc.truncationError<<" CPU fallback, twist radius="<<glm::length(twist.full)<<"\n";
}
void solver() {
    TwoBoneIK ik;
    V3 root(0), pole(0,1,0);
    auto s=ik.solve(root,{5,0,0},pole,3,4);
    CHECK(std::abs(glm::degrees(s.angle)-90)<1e-10 && s.residual<1e-8);
    CHECK(glm::distance(s.joint,V3(1.8,2.4,0))<1e-10);
    s=ik.solve(root,{5,0,0},{1,0,0},3,4);
    CHECK(s.degenerate && s.joint.y>0);
    s=ik.solve(root,{9,0,0},pole,3,4);
    CHECK(s.end.x==7 && s.residual==2);
    s=ik.solve(root,root,pole,3,4);
    CHECK(s.degenerate && s.residual==1);
    CHECK(ik.solve(root,root,pole,3,3).residual==0);
    rejects([&]{ik.solve(root,root,pole,0,4);},"zero length");
    Rig rig{{"hip","knee","ankle","toe"},{-1,0,1,2},Pose(4)};
    rig.rest[1].t.x=3; rig.rest[2].t.x=4; rig.rest[3].t.x=1;
    rig.prepare();
    auto pose=rig.rest;
    double worst=0;
    V3 previous(0);
    for(int i=0;i<=200;++i) {
        auto goal=V3(5,i*.01-1,0);
        auto res=ik.apply(rig,pose,2,goal,{1,0,0});
        if(i==100) CHECK(res.degenerate);
        auto world=rig.fk(pose);
        if(i) CHECK(glm::distance(previous,V3(world[1][3]))<.05);
        previous=V3(world[1][3]);
        auto tip=V3(world[2][3]);
        worst=std::max(worst,glm::distance(tip,goal));
        CHECK(glm::distance(V3(world[3][3]),tip+(tip-V3(world[1][3]))*.25)<1e-7);
    }
    std::cout<<"IK 201 targets, max FK error="<<worst<<"\n";
    CHECK(worst<1e-4);
}
int main(int argc,char** argv) try {
    CHECK(argc==2);
    arm(argv[1]);skin();solver();
} catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
