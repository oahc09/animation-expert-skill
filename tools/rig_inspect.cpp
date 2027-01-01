#include "gltf.hpp"
#include <fstream>
#include <iostream>
#include <json.hpp>
using namespace anim;
using Json=nlohmann::json;
static std::string read(const char* path) {
    std::ifstream file(path,std::ios::binary);
    if(!file) throw std::invalid_argument(std::string("cannot open ")+path);
    return {std::istreambuf_iterator<char>(file),{}};
}
static Json coords(V3 p) {return {p.x,p.y,p.z};}
static Json bones(const Rig& r,const std::vector<Mat>& w) {
    auto list=Json::array();
    for(std::size_t i=0;i<r.ids.size();++i)
        list.push_back({{"id",r.ids[i]},{"parent",r.parent[i]},{"position",coords(V3(w[i][3]))}});
    return list;
}
int main(int argc,char** argv) try {
    if(argc==3 && std::string(argv[1])=="--order") {
        auto arm=Rig2D::parse(read(argv[2]));
        Json report={{"schema",1},{"space","world"},{"operations",Json::array()},{"trace",Json::array()}};
        const auto& ops=arm.updatePlan->ops;
        for(std::size_t i=0;i<ops.size();++i) {
            std::vector<std::string> reads;
            for(auto dep:ops[i].read) reads.push_back(ops[dep].id);
            report["operations"].push_back({{"output",ops[i].id},{"reads",reads},{"revision",arm.instance.revisions[i]}});
        }
        for(const auto& op:arm.instance.trace) report["trace"].push_back({{"id",op.id},{"causes",op.changed}});
        report["bones"]=bones(arm.bones,arm.world);std::cout<<report.dump(2)<<"\n";return 0;
    }
    if(argc!=3) throw std::invalid_argument("rig_inspect rig.json model.gltf");
    auto arm=Rig2D::parse(read(argv[1]));
    auto asset=GltfAdapter::read(read(argv[2]));
    auto world=asset.rig.fk(asset.rig.rest);
    Json report;
    report["arm"]=bones(arm.bones,arm.world);
    report["model"]=bones(asset.rig,world);
    for(auto& slot:arm.layers.draw())
        report["layers"].push_back({{"slot",slot.id},{"bone",slot.bone},{"attachment",slot.attachment}});
    for(auto& m:asset.meshes) {
        auto& skin=asset.skins.at(m.skin);
        auto palette=SkinCPU::palette(skin,world,world.at(m.node));
        Json info;
        info["node"]=m.node;
        info["joints"]=skin.joints;
        info["triangles"]=m.indices;
        for(auto& mat:palette) {
            auto entries=Json::array();
            for(int c=0;c<4;++c) for(int r=0;r<4;++r) entries.push_back(mat[c][r]);
            info["palette"].push_back(entries);
        }
        for(std::size_t i=0;i<m.positions.size();++i) {
            auto p=m.positions[i];
            auto res=SkinCPU::vertex(p,palette,m.weights[i],1e-4);
            std::vector<double> weights(palette.size(),0.);
            for(auto& w:m.weights[i]) weights.at(w.joint)+=w.weight;
            info["vertices"].push_back({{"position",coords(p)},{"weights",weights},
                {"restDelta",glm::distance(p,res.full)},{"truncation",res.truncationError},
                {"fallback",res.cpuFallback}});
        }
        report["meshes"].push_back(info);
    }
    TwoBoneIK ik;
    for(int i=0;i<=180;++i) {
        auto s=ik.solve(V3(0),V3(i/20.,0,0),V3(0,1,0),3,4);
        report["ik"].push_back({{"target",i/20.},{"joint",coords(s.joint)},{"end",coords(s.end)},
                                {"residual",s.residual},{"degenerate",s.degenerate}});
    }
    std::cout<<report.dump()<<"\n";
} catch(const std::exception& e) {std::cerr<<e.what()<<"\n";return 2;}
