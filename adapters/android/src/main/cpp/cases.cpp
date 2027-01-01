#include <jni.h>
#include <memory>
#include "biped.hpp"
#include "frame.hpp"
#include "pose_json.hpp"

namespace {
using namespace anim;
thread_local std::unique_ptr<biped_scene::Runner> runner;
thread_local int previous=-1,steps=0;
}

extern "C" JNIEXPORT jint JNICALL Java_org_animlab_LabGPU_frame(JNIEnv* env,jclass,jint tick,jlongArray stamp) {
    static const FrameSampler frames=FrameSampler::fixed(60,30);
    Clock clock;
    if(tick>=24) clock.speed(800000,-1);
    if(tick>=36) {clock.seek(1200000,1600000);clock.speed(1200000,1);}
    Time at=(tick*1000000LL+(tick>=24 && tick<36?0:29))/30;
    jlong times[]={at,clock.at(at)};
    if(stamp) env->SetLongArrayRegion(stamp,0,2,times);
    return jint(frames.sample(times[1]));
}

extern "C" JNIEXPORT jstring JNICALL Java_org_animlab_LabGPU_biped(JNIEnv* env,jclass,jint tick,
        jint mode,jfloatArray dst,jboolean record) {
    try {
        if(!dst) { runner.reset(); previous=-1; return nullptr; }
        if(tick<0 || tick>120 || env->GetArrayLength(dst)!=486)
            throw std::invalid_argument("biped packet");
        if(!runner) {
            runner=std::make_unique<biped_scene::Runner>();
            runner->noIK=mode==1;
            runner->noRoot=mode==2;
            runner->noCompression=mode==3;
            if(runner->noCompression) runner->bake=BakeClip(runner->src,runner->raw,1000000,32);
        }
        if(tick==previous) return nullptr;
        if(tick<previous) {runner->restart();previous=-1;}
        if(previous<0) steps=0;
        while(previous<tick) {
            auto pose=runner->sample(((++previous)*1000000LL+29)/30);
            for(auto& e:pose.events) if(e.rfind("step:",0)==0) ++steps;
            if(previous!=tick) continue;
            float out[486]{};
            int index=0;
            for(int variant=0;variant<2;++variant) {
                auto& root=pose.roots[variant];
                auto camera=biped_scene::xrot(.19)*glm::angleAxis(-.94,V3(0,1,0))*root.r;
                for(auto& joint:pose.worlds[variant]) {
                    Mat view=glm::mat4_cast(camera)*joint;
                    for(int c=0;c<4;++c) for(int r=0;r<4;++r) out[index++]=float(view[c][r]);
                }
                out[480+variant]=float(root.t.x);
            }
            out[482]=float(pose.slip);
            out[483]=pose.baked;
            out[484]=pose.running;
            out[485]=float(steps);
            env->SetFloatArrayRegion(dst,0,486,out);
            if(record) {
                using namespace pose_json;
                auto at=(tick*1000000LL+29)/30;
                static const auto frames=FrameSampler::fixed(60,30);
                Json row={{"events",pose.events},{"phaseUs",std::to_string(pose.phase)},
                    {"logicalUs",std::to_string(at)},{"atUs",std::to_string(at)},{"frame",frames.sample(at)},
                    {"state",pose.running?"run":"walk"},{"baked",pose.baked},{"footSlipM",pose.slip},
                    {"lock",!runner->noIK},{"mask",{0,1,1}}};
                for(int v=0;v<2;++v) {
                    const char* prefix=v?"long.":"base.";
                    addBones(row,v?runner->longLeg:runner->src,pose.worlds[v],prefix);
                    auto& root=pose.roots[v];
                    row["roots"][prefix]={{"p",xyz(root.t)},{"q",{root.r.x,root.r.y,root.r.z,root.r.w}}};
                }
                return env->NewStringUTF(row.dump().c_str());
            }
        }
    } catch(const std::exception& e) {
        env->ThrowNew(env->FindClass("java/lang/IllegalStateException"),e.what());
    }
    return nullptr;
}
