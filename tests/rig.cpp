#include "rig_checks.hpp"
#include "scaled_hinge_checks.hpp"
#include "deform.hpp"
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

void slotRuntime() {
    const std::string raw=R"({"version":1,"bones":[{"id":"root"}],
      "slots":[{"id":"face","bone":"root","attachment":"face-a"},{"id":"trim","bone":"root","attachment":"trim"}],
      "attachments":[{"id":"face-a","name":"same","owner":"face","topology":"tri","pointCount":3},
       {"id":"face-link","name":"blue","owner":"face","topology":"tri","pointCount":3},
       {"id":"costume","name":"same","owner":"cloth","topology":"tri","pointCount":3},
       {"id":"same-owner-new-mesh","owner":"face","topology":"quad","pointCount":4},
       {"id":"unloaded","ready":false},{"id":"trim"}]})";
    auto rig=Rig2D::parse(raw);auto& r=rig.layers;
    std::vector<V2> offsets{{1,0},{2,0},{3,0}};
    r.setDeform("face","face","tri",offsets);
    r.slots[0].sequence=7;r.change("face","face-link");
    CHECK(r.slots[0].deform==offsets && r.slots[0].sequence==-1);
    r.change("face","same-owner-new-mesh");CHECK(r.slots[0].deform.empty());
    r.change("face","face-a");r.setDeform("face","face","tri",offsets);
    r.change("face","costume");CHECK(r.slots[0].deform.empty());
    rejects([&]{r.setDeform("face","face","tri",offsets);},"owner");
    r.change("face","face-a");r.setDeform("face","face","tri",offsets);
    SlotFrame invalid;invalid.attachments={{"face","costume"},{"trim","unloaded"}};
    rejects([&]{r.apply(invalid);},"unavailable");
    CHECK(r.slots[0].attachment=="face-a" && r.slots[0].deform==offsets);
    SlotFrame duplicate;duplicate.drawOrder=Order{0,0};rejects([&]{r.apply(duplicate);},"order");
    duplicate.drawOrder=Order{2,0};rejects([&]{r.apply(duplicate);},"order");
    SlotFrame hide;hide.visibility["face"]=false;
    SlotFrame change;change.attachments["face"]="costume";change.drawOrder=Order{1,0};
    change.visibility["face"]=true;
    std::vector<SlotKey> keys{{10,hide},{20,change}};
    r.sample(keys,20);CHECK(r.draw().size()==2 && r.draw()[1].id=="face" && r.draw()[1].attachment=="costume");
    r.sample(keys,10);CHECK(r.slots.size()==2 && r.draw().size()==1 && r.draw()[0].id=="trim");
    r.sample(keys,0);CHECK(r.draw().size()==2 && r.draw()[0].attachment=="face-a");
    r.slots[0].manual=true;r.apply(change,true);CHECK(r.slots[0].attachment=="face-a");
    rejects([&]{r.sample({{20,change},{15,hide}},20);},"unordered");
    CHECK(r.slots[0].manual && rig.world[0]==Mat(1));
    r.slots[0].manual=false;
    ResolvedSkin base{{"face","face-a"},{"trim","trim"}}, old=base;
    r.composeSkin(SkinMatch::OldIdentity,old,{},{{{"face","face-link"}}});
    CHECK(r.slots[0].attachment=="face-link" && r.appearanceRevision==1);
    r.composeSkin(SkinMatch::OldIdentity,old,{},{{{"face","costume"}}});
    CHECK(r.slots[0].attachment=="face-link" && r.appearanceRevision==1);
    r.composeSkin(SkinMatch::DefaultFallback,{},base,{{{"face","costume"},{"trim","unloaded"}}},{"trim"});
    CHECK(r.slots[0].attachment=="costume" && r.slots[1].attachment=="trim");
    auto v=r.appearanceRevision;
    rejects([&]{r.composeSkin(SkinMatch::Layered,{},base,{{{"trim","unloaded"}}});},"unavailable");
    CHECK(r.appearanceRevision==v && r.slots[0].attachment=="costume");
    r.composeSkin(SkinMatch::DefaultFallback,{},{{"face","face-a"}},{},{},true);
    CHECK(r.draw().size()==1 && r.slots[1].attachment.empty());
    r.composeSkin(SkinMatch::Layered,{},base,{{{"face","costume"}},{{"face","face-link"}}});
    CHECK(r.slots[0].attachment=="face-link" && r.slots[1].attachment=="trim");
}

void versionedUpdate() {
    auto a=Rig2D::parse(R"({"version":1,
      "bones":[{"id":"tip","parent":"arm","x":2},{"id":"goal","x":10},{"id":"arm","parent":"root","x":2},{"id":"root"},{"id":"island","x":9}],
      "slots":[],"constraints":[{"id":"land","type":"world-translation","bone":"arm","target":"goal","mix":0.5}]})");
    // setup arm x=2; constrain to halfway to 10, then recompute tip from 6.
    CHECK(a.world[2][3].x==6 && a.world[0][3].x==8);
    std::vector<Rig2D> population(100,a);
    auto pose=a.bones.rest;pose[1].t.x=14;
    population[37].update(pose);
    auto& live=population[37];CHECK(live.world[0][3].x==10 && live.world[2][3].x==8);
    for(std::size_t i=0;i<population.size();++i) {
        CHECK(population[i].updatePlan==a.updatePlan);
        if(i!=37) CHECK(population[i].world==a.world && population[i].instance.revisions==a.instance.revisions);
    }
    bool sawPin=false,sawRecompute=false;
    for(auto& item:live.instance.trace) {
        if(item.id=="arm@land") {sawPin=true;CHECK(item.changed==std::vector<std::string>{"goal@setup"});}
        if(item.id=="tip@land") {sawRecompute=true;CHECK(item.changed==std::vector<std::string>{"arm@land"});}
        CHECK(item.id!="island@setup");
    }
    CHECK(sawPin && sawRecompute);
    auto old=live.instance.revisions;live.update(pose);
    CHECK(live.instance.trace.empty() && live.instance.revisions==old);
    for(int i=-30;i<=30;++i) {
        pose[1].t={double(i),double(2*i),0};pose[3].r=glm::angleAxis(i*.01,V3(0,0,1));live.update(pose);
        auto base=live.bones.fk(pose);auto constrained=base[2];
        constrained[3]=(base[2][3]+base[1][3])*.5;
        auto expected=constrained*pose[0].matrix();
        CHECK(glm::distance(V3(live.world[0][3]),V3(expected[3]))<1e-12);
        UpdateState2D fresh;CHECK(live.world==fresh.evaluate(*a.updatePlan,pose,true));
    }
    rejects([]{Rig2D::parse(R"({"version":1,"bones":[{"id":"parent"},{"id":"child","parent":"parent"}],
        "slots":[],"constraints":[{"id":"pin","type":"world-translation","bone":"parent","target":"child"}]})");},
        "pin -> child -> parent -> pin");
    rejects([]{Rig2D::parse(R"({"version":1,"bones":[{"id":"a"}],"slots":[],
        "constraints":[{"id":"A","after":["B"]},{"id":"B","after":["A"]}]})");},"A -> B -> A");
}
void deformSpaces() {
    auto grid=ParameterGrid::build({{{0,0},{0,0}},{{1,0},{2,0}},{{0,1},{4,0}},{{1,1},{6,0}}});
    bool missing=true;
    CHECK(grid.sample({.5,.5},GridBounds::Clamp,&missing)==V2(3,0) && !missing);
    CHECK(grid.sample({2,.5})==V2(4,0) && grid.sample({2,.5},GridBounds::Extrapolate)==V2(6,0));
    auto sparseGrid=ParameterGrid::build({{{0,0},{0,0}},{{1,0},{2,0}},{{0,1},{4,0}}});
    CHECK(sparseGrid.sample({1,1},GridBounds::Clamp,&missing)==V2(4,0) && missing);
    rejects([]{ParameterGrid::build({{{0,0},{0,0}},{{0,0},{1,1}}});},"duplicate");
    auto m=shift(10,20);CHECK(transformDelta(m,{3,4})==V2(3,4));
    auto turn=m*glm::rotate(Mat(1),glm::radians(90.),V3(0,0,1));
    CHECK(glm::distance(transformDelta(turn,{3,0}),V2(0,3))<1e-10);
    std::vector<V2> bind{{0,0},{1,0},{0,1}};std::vector<std::vector<LocalInfluence>> noWeights(3);
    Slot s{"head","head-old",0};Attachment2D face{"head-old","face","face","tri",3,true};
    auto abs=DeformBuffer::unpack(DeformSpace::AbsoluteBind,"face","tri",bind,{{1,{{2,0}}}});
    CHECK((abs.evaluate(s,face,{m},bind,noWeights)==std::vector<V2>{{10,20},{12,20},{10,21}}));
    auto dense=DeformBuffer::unpack(DeformSpace::AbsoluteBind,"face","tri",bind,{{0,{{0,0},{2,0},{0,1}}}});
    CHECK(abs.values==dense.values);abs.requireOwner("face","tri");
    rejects([&]{abs.requireOwner("newFace","tri");},"stale");
    rejects([&]{DeformBuffer::unpack(DeformSpace::WorldCorrection,"a","t",bind,{{0,{{1,0},{2,0}}},{1,{{0,0}}}});},"overlapping");
    auto different=face;different.id="head-new";different.owner="newFace";
    s.attachment=different.id;
    rejects([&]{abs.evaluate(s,different,{m},bind,noWeights);},"stale deform owner");
    rejects([&]{abs.evaluate(s,face,{m},bind,noWeights);},"stale or unready");
    s.attachment=face.id;face.pointCount=1;
    std::vector<std::vector<LocalInfluence>> weights{{{0,{1,0},{0,0},.25},{1,{1,0},{0,0},.75}}};
    auto local=DeformBuffer::unpack(DeformSpace::InfluenceLocalDelta,"face","tri",std::vector<V2>(2),{{1,{{2,0}}}});
    V2 weighted=local.evaluate(s,face,{m,turn},{{1,0}},weights)[0];
    CHECK(glm::distance(weighted,V2(10.25,22.25))<1e-10);
    auto post=DeformBuffer::unpack(DeformSpace::WorldCorrection,"face","tri",{{1,0}},{{0,{{2,0}}}});
    CHECK(glm::distance(post.evaluate(s,face,{m,turn},{{1,0}},weights)[0],V2(12.25,20.75))<1e-10);
    rejects([&]{dense.evaluate(s,face,{m},{{1,0}},weights);},"count");
    rejects([&]{local.evaluate(s,face,{m},{{1,0}},{ { } });},"influence count");
}
void chainIK() {
    auto id=Mat(1);auto plus=ChainIK2D::solve(id,{{0,0},{3,0},{7,0}},{5,0});
    auto minus=ChainIK2D::solve(id,{{0,0},{3,0},{7,0}},{5,0},-1);
    CHECK(plus.converged && plus.reachable && plus.local[1].y>0 && minus.local[1].y<0);
    CHECK(glm::distance(plus.local[1],V2(1.8,2.4))<1e-12);
    auto far=ChainIK2D::solve(id,{{0,0},{3,0},{7,0}},{9,0});
    CHECK(!far.reachable && !far.converged && far.worldResidual==2);
    auto near=ChainIK2D::solve(id,{{0,0},{1,0},{6,0},{7,0}},{1,0});
    CHECK(!near.reachable && near.worldResidual==2 && glm::length(near.local[2]-near.local[1])==5);
    auto zero=ChainIK2D::solve(id,{{0,0},{3,0},{6,0}},{0,0});
    CHECK(zero.converged && glm::distance(zero.local[1],zero.local[2])==3);
    auto parent=shift(11,13)*glm::scale(Mat(1),V3(-2,3,1));parent[1].x=.8;
    CHECK(std::abs(ChainIK2D::aim(parent,{0,0},V2(parent*V4(0,2,0,1)),0)-std::acos(0.))<1e-12);
    CHECK(ChainIK2D::aim(parent,{0,0},{11,13},.3)==.3);
    std::vector<V2> points{{0,0},{1,0},{2,0},{3,0},{4,0}};
    for(auto goal:{V2(1.3,.8),V2(2.2,0),V2(-1.1,-.8)}) {
        auto w=V2(parent*V4(goal,0,1));auto s=ChainIK2D::solve(parent,points,w,1,1e-5);
        CHECK(s.reachable && s.converged && s.worldResidual<4e-5 && s.iterationResidual.size()<=16);
        CHECK(s.local.front()==points.front());
        for(std::size_t i=1;i<points.size();++i) CHECK(std::abs(glm::distance(s.local[i-1],s.local[i])-1)<1e-10);
    }
    auto capped=ChainIK2D::solve(id,points,{1.3,.8},1,1e-10,1);
    CHECK(capped.reachable && !capped.converged && capped.iterationResidual.size()==1);
    rejects([&]{ChainIK2D::solve(id,{{0,0},{0,0}},{2,3});},"zero length");
    rejects([&]{ChainIK2D::aim(Mat(0),{0,0},{2,3},0);},"singular");
}
int main(int argc,char** argv) try {
    CHECK(argc==2);
    arm(argv[1]);skin();solver();slotRuntime();versionedUpdate();deformSpaces();chainIK();scaledHingeChecks();
} catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
