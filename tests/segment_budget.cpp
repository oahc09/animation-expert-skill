#include "rig_checks.hpp"
#include "optimize.hpp"
#include <algorithm>
#include <chrono>
#include <iomanip>
#include <random>

using namespace anim;
int main(int argc,char** argv) try {
    Rig rig{{"root","oneMetreTip"},{-1,0},Pose(2)};rig.rest[1].t.x=1;rig.prepare();
    Track tr{0,Property::Rotation,Interpolation::Linear};
    for(int i=0;i<96;++i) {
        V4 q(0);
        if(i<32) {
            // Exactly encodable coarse rotations, with real alternating (not constant/decimatable) keys.
            q.x=std::sqrt(2.)*(double(34+(i%2)*5)/63.-.5);
            q.y=std::sqrt(2.)*(double(32+(i%3)*2)/63.-.5);
            q.z=std::sqrt(2.)*(double(30+(i%4)*2)/63.-.5);
            q.w=std::sqrt(1.-glm::dot(q,q));
        }else{
            auto a=glm::normalize(V3(std::cos(i*.7),std::sin(i*.35),.6));auto v=glm::angleAxis(.1+std::sin(i*.53)*1.8,a);
            q=V4(v.x,v.y,v.z,v.w);
        }
        tr.times.push_back(i*10000);tr.values.push_back(i%3?q:-q);
    }
    Clip source{"mixed",{tr}};
    auto c=ClipOptimizer{.001,.10,true,true}.compress(rig,source);
    CHECK(c.segmented.size()==1 && c.segmented[0] && !c.packed[0]);
    auto& bits=*c.segmented[0];CHECK(bits.precision.front()==6);
    CHECK(*std::max_element(bits.precision.begin(),bits.precision.end())>=10);
    auto round=bits.decode(0);CHECK(round.values.size()==c.clip.tracks[0].values.size());
    PoseSampler p0,p1;double tip=0,angle=0;
    for(Time us=59;us<950000;us+=283) {
        auto aa=p0.sample(rig,source,us)[0].r,bb=p1.sample(rig,c.clip,us)[0].r;
        tip=std::max(tip,glm::distance(aa*V3(1,0,0),bb*V3(1,0,0)));
        auto d=glm::normalize(glm::inverse(aa)*bb);
        angle=std::max(angle,glm::degrees(2*std::atan2(glm::length(V3(d.x,d.y,d.z)),std::abs(d.w))));
    }
    CHECK(tip<=.001 && angle<=.1);
    auto legacy=ClipOptimizer{.001,.1,true,false}.compress(rig,source);
    CHECK(bits.data.size()<legacy.bytes);CHECK(!ClipOptimizer().adaptiveRotation);
    auto strict=ClipOptimizer{0,0,true,true}.compress(rig,source);
    CHECK(!strict.segmented[0]&&!strict.packed[0]);
    auto broken=bits;broken.data.pop_back();rejects([&]{broken.decode(0);},"truncated");
    broken=bits;broken.data[1]=3;rejects([&]{broken.decode(0);},"attributes");
    broken=bits;broken.data[18]=1;rejects([&]{broken.decode(0);},"boundary");
    std::vector<double> us;volatile double sink=0;
    for(int j=0;j<500;++j){
        auto a=std::chrono::steady_clock::now();auto q=bits.decode(0);sink+=q.values[j%q.values.size()].x;
        auto b=std::chrono::steady_clock::now();us.push_back(std::chrono::duration<double,std::micro>(b-a).count());
    }
    std::sort(us.begin(),us.end());
    if(argc==2){
        std::ofstream file(argv[1]);file<<std::setprecision(9)<<"{\n  \"scope\": \"single host CPU, 1m chain, 96 keys, dense off-grid oracle; times not a device or universal bound\",\n"
          <<"  \"adaptiveBytes\": "<<bits.data.size()<<", \"fixed16Bytes\": "<<legacy.bytes<<", \"precisions\": [";
        for(size_t i=0;i<bits.precision.size();++i)file<<(i?",":"")<<bits.precision[i];
        file<<"],\n  \"tipMaxMm\": "<<1000*tip<<", \"angleMaxDeg\": "<<angle<<",\n  \"decodeRuns\": 500, \"decodeP50us\": "<<us[250]<<", \"decodeP95us\": "<<us[475]<<", \"decodeWorstUs\": "<<us.back()<<"\n}\n";
    }
    std::cout<<"adaptive="<<bits.data.size()<<" fixed="<<legacy.bytes<<" tip mm="<<1000*tip<<" angle="<<angle<<"\n";
    return 0;
} catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
