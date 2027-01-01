#include <jni.h>
#include <android/trace.h>
#include <glm/gtc/matrix_transform.hpp>
#include <cmath>
#include "frame.hpp"
#include "optimize.hpp"
#include "lamb.hpp"
#include "pose_json.hpp"
#include <memory>

namespace {
using namespace anim;
constexpr int segments=64,bones=4;
thread_local std::unique_ptr<lamb_scene::Lamb> sheep;
struct Trace {
    explicit Trace(const char* name){ATrace_beginSection(name);}
    ~Trace(){ATrace_endSection();}
};
struct Vertex {V3 p;V4 weights;};
Vertex vertex(int i) {
    double u=(i/2)/double(segments),v=1-u;
    return {{1.6*u-.8,(i%2?1:-1)*(.012+.19*std::sin(u*3.14159265)),0},
            {v*v*v,3*v*v*u,3*v*u*u,u*u*u}};
}
std::vector<Mat> palette(double seconds,double drag) {
    std::vector<Mat> out;
    for(int i=0;i<bones;++i) {
        auto phase=seconds*2.2-i*1.3;
        V3 pivot{1.6*i/3-.8,0,0};
        auto m=glm::translate(Mat(1),pivot+V3(0,.21*std::sin(phase)+drag*.28*i/3,0));
        out.push_back(glm::translate(glm::rotate(m,.45*std::cos(phase),V3(0,0,1)),-pivot));
    }
    return out;
}
jfloatArray floats(JNIEnv* env,const std::vector<float>& data) {
    auto arr=env->NewFloatArray(data.size());
    if(arr) env->SetFloatArrayRegion(arr,0,data.size(),data.data());
    return arr;
}
}
extern "C" JNIEXPORT void JNICALL Java_org_animlab_SceneActivity_reset(JNIEnv* env,jclass,jbyteArray data,jboolean continuous) {
    sheep.reset();
    if(!data) return;
    try {
        std::string text(env->GetArrayLength(data),' ');
        env->GetByteArrayRegion(data,0,text.size(),reinterpret_cast<jbyte*>(text.data()));
        auto rig=std::make_unique<lamb_scene::Lamb>(text,42,continuous);
        if(rig->rig.world.size()!=20) throw std::invalid_argument("expected 20 bones");
        sheep=std::move(rig);
    } catch(const std::exception& e) {
        env->ThrowNew(env->FindClass("java/lang/IllegalArgumentException"),e.what());
    }
}
extern "C" JNIEXPORT jstring JNICALL Java_org_animlab_SceneActivity_step(JNIEnv* env,jclass,jlong us,jfloatArray dst,jlongArray timing,jboolean record) {
    Trace trace("scene.sample");
    try {
        if(!sheep || env->GetArrayLength(dst)!=68) throw std::invalid_argument("scene packet");
        sheep->replay.profileConstraints=timing!=nullptr;
        sheep->replay.constraintNs=0;
        auto b=sheep->sample(us);
        if(timing) {
            jlong ns=sheep->replay.constraintNs;
            env->SetLongArrayRegion(timing,0,1,&ns);
        }
        float out[68]{};
        int n=0;
        for(auto& m:sheep->rig.world) {
            out[n++]=float(m[3].x);
            out[n++]=float(m[3].y);
        }
        out[40]=float(b.wind);
        out[41]=b.blink;
        out[42]=sheep->rig.layers.slots.at(2).attachment=="mint";
        static const auto frames=FrameSampler::fixed(60,30);
        out[43]=float(frames.sample(us));
        n=44;
        for(auto p:b.particles) {
            if(n>=68) break;
            out[n++]=float(p.x);
            out[n++]=float(p.y);
        }
        env->SetFloatArrayRegion(dst,0,68,out);
        if(record) {
            pose_json::Json row={{"events",sheep->events},{"phaseUs",std::to_string(us%2000000)},
                {"state",sheep->graph.state()},{"wind",b.wind},{"eye",int(b.blink)},{"mask",{1,1,1}}};
            pose_json::addBones(row,sheep->rig.bones,sheep->rig.world);
            for(auto& s:sheep->rig.layers.draw()) row["slots"].push_back(s.attachment);
            return env->NewStringUTF(row.dump().c_str());
        }
        if(sheep->events.empty()) return nullptr;
        std::string events;
        for(auto& event:sheep->events) events+=(events.empty()?"":",")+event;
        return env->NewStringUTF(events.c_str());
    } catch(const std::exception& e) {
        env->ThrowNew(env->FindClass("java/lang/IllegalStateException"),e.what());
        return nullptr;
    }
}
extern "C" JNIEXPORT jint JNICALL Java_org_animlab_SkinGPU_path(JNIEnv*,jclass,jint n,jint v,jint size,jint units) {
    return int(Capabilities{v,size,units}.choose(n));
}
extern "C" JNIEXPORT jfloatArray JNICALL Java_org_animlab_SkinGPU_vertices(JNIEnv* env,jclass) {
    std::vector<float> values;
    for(int i=0;i<2*(segments+1);++i) {
        auto v=vertex(i);
        for(double d:{v.p.x,v.p.y,v.p.z,v.weights.x,v.weights.y,v.weights.z,v.weights.w})
            values.push_back(float(d));
    }
    return floats(env,values);
}
extern "C" JNIEXPORT jfloatArray JNICALL Java_org_animlab_SkinGPU_sample(JNIEnv* env,jclass,jlong us,jfloatArray input,jboolean reference) {
    Trace trace("anim.sample");
    float drag=0;
    if(input && env->GetArrayLength(input)) env->GetFloatArrayRegion(input,env->GetArrayLength(input)-1,1,&drag);
    auto matrices=palette(us/1e6,drag);
    std::vector<float> values;
    for(auto& m:matrices) for(int c=0;c<4;++c) for(int r=0;r<4;++r) values.push_back(float(m[c][r]));
    if(reference) for(int i=0;i<2*(segments+1);++i) {
        auto v=vertex(i);
        std::vector<Influence> weights;
        for(int j=0;j<4;++j) weights.push_back({std::size_t(j),v.weights[j]});
        auto p=SkinCPU::vertex(v.p,matrices,weights,0).full;
        for(int j=0;j<3;++j) values.push_back(float(p[j]));
    }
    return floats(env,values);
}
extern "C" JNIEXPORT jbyteArray JNICALL Java_org_animlab_SkinGPU_decode(JNIEnv* env,jclass,jbyteArray encoded,jlong us) {
    Trace trace("anim.decode");
    try {
        Bytes bytes(env->GetArrayLength(encoded));
        env->GetByteArrayRegion(encoded,0,bytes.size(),reinterpret_cast<jbyte*>(bytes.data()));
        WebPAdapter webp(std::move(bytes));
        if(webp.width()!=128 || webp.height()!=128 || webp.count()!=12) throw std::invalid_argument("quadrants fixture");
        CanvasCompositor canvas(128,128,3*128*128*4);
        auto index=FrameSampler({40000,80000,30000}).sample(us)+(us/150000%4)*3;
        auto pixels=canvas.seek(index,[&](std::size_t i){return webp.decode(i);});
        auto result=env->NewByteArray(pixels.size()*4);
        if(result) env->SetByteArrayRegion(result,0,pixels.size()*4,reinterpret_cast<jbyte*>(pixels.data()));
        return result;
    } catch(const std::exception& e) {
        env->ThrowNew(env->FindClass("java/lang/IllegalArgumentException"),e.what());
        return nullptr;
    }
}
