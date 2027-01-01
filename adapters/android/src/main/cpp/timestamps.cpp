#include <jni.h>
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <cstring>

namespace {
struct StampReader {
    EGLDisplay display=EGL_NO_DISPLAY;
    EGLSurface surface=EGL_NO_SURFACE;
    PFNEGLGETNEXTFRAMEIDANDROIDPROC next=nullptr;
    PFNEGLGETFRAMETIMESTAMPSANDROIDPROC times=nullptr;
};
thread_local StampReader reader;
}
extern "C" JNIEXPORT jboolean JNICALL Java_org_animlab_FrameCapture_enable(JNIEnv*,jclass) {
    auto d=eglGetCurrentDisplay();
    auto s=eglGetCurrentSurface(EGL_DRAW);
    const char* ext=eglQueryString(d,EGL_EXTENSIONS);
    if(!ext || !std::strstr(ext,"EGL_ANDROID_get_frame_timestamps")) return false;
    auto supported=reinterpret_cast<PFNEGLGETFRAMETIMESTAMPSUPPORTEDANDROIDPROC>(
        eglGetProcAddress("eglGetFrameTimestampSupportedANDROID"));
    reader={d,s,reinterpret_cast<PFNEGLGETNEXTFRAMEIDANDROIDPROC>(eglGetProcAddress("eglGetNextFrameIdANDROID")),
            reinterpret_cast<PFNEGLGETFRAMETIMESTAMPSANDROIDPROC>(eglGetProcAddress("eglGetFrameTimestampsANDROID"))};
    return supported && reader.next && reader.times && eglSurfaceAttrib(d,s,EGL_TIMESTAMPS_ANDROID,EGL_TRUE)
        && supported(d,s,EGL_DISPLAY_PRESENT_TIME_ANDROID) && supported(d,s,EGL_RENDERING_COMPLETE_TIME_ANDROID);
}
extern "C" JNIEXPORT jlong JNICALL Java_org_animlab_FrameCapture_nextId(JNIEnv*,jclass) {
    EGLuint64KHR id=0;
    return reader.next(reader.display,reader.surface,&id)?jlong(id):-1;
}
extern "C" JNIEXPORT void JNICALL Java_org_animlab_FrameCapture_resolve(JNIEnv* env,jclass,jlong id,jlongArray result) {
    EGLint names[]={EGL_RENDERING_COMPLETE_TIME_ANDROID,EGL_DISPLAY_PRESENT_TIME_ANDROID};
    EGLnsecsANDROID times[2];
    jlong values[2]={-1,-1};
    if(id>=0 && reader.times(reader.display,reader.surface,id,2,names,times)) {
        values[0]=times[0];
        values[1]=times[1];
    }
    env->SetLongArrayRegion(result,0,2,values);
}
