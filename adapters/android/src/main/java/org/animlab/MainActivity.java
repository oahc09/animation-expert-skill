package org.animlab;

import android.app.Activity;
import android.graphics.Typeface;
import android.opengl.GLSurfaceView;
import android.os.Bundle;
import android.os.Trace;
import android.util.Log;
import android.view.Choreographer;
import android.view.Gravity;
import android.view.MotionEvent;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.IOException;
import java.util.Arrays;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import javax.microedition.khronos.egl.EGLConfig;
import javax.microedition.khronos.opengles.GL10;

public final class MainActivity extends Activity implements GLSurfaceView.Renderer, Choreographer.FrameCallback {
    private static final String TAG="AnimLab";
    private static final class Packet {
        final int generation,scene;
        final float[] matrices;
        final byte[] pixels;
        Packet(int generation,int scene,float[] matrices,byte[] pixels) {
            this.generation=generation;this.scene=scene;this.matrices=matrices;this.pixels=pixels;
        }
    }
    private final AtomicInteger generation=new AtomicInteger();
    private final AtomicReference<Packet> latest=new AtomicReference<>();
    private final ExecutorService worker=Executors.newSingleThreadExecutor();
    private final AtomicBoolean busy=new AtomicBoolean();
    private final float[] touch=new float[32];
    private int pending=1,scene;
    private int lastDrawn=-1;
    private long lastNanos,elapsed;
    private boolean running,verified;
    private GLSurfaceView surface;
    private FrameLayout contentRoot;
    private NativeBackPreview.Registration backRegistration;
    private SkinGPU renderer;
    private TextView metrics,mode;
    private byte[] source;

    private TextView text(LinearLayout box,String value,int sp,int color,boolean bold) {
        TextView v=new TextView(this);
        v.setText(value);
        v.setTextSize(sp);
        v.setTextColor(color);
        v.setTypeface(Typeface.create(bold?"sans-serif-medium":"sans-serif",Typeface.NORMAL));
        v.setPadding(0,12,0,12);
        box.addView(v);
        return v;
    }
    private LinearLayout group(FrameLayout root,int gravity) {
        LinearLayout box=new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        int pad=Math.round(28*getResources().getDisplayMetrics().density);
        box.setPadding(pad,pad*2,pad,pad*2);
        root.addView(box,new FrameLayout.LayoutParams(-1,-2,gravity));
        return box;
    }
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        FrameLayout root=new FrameLayout(this);
        contentRoot=root;
        surface=new GLSurfaceView(this);
        surface.setEGLContextClientVersion(3);
        surface.setRenderer(this);
        surface.setRenderMode(GLSurfaceView.RENDERMODE_WHEN_DIRTY);
        root.addView(surface);
        LinearLayout header=group(root,Gravity.TOP);
        text(header,"ANIMATION LAB    /    01",13,0xff6ee5da,true);
        text(header,"Skinning",36,0xfff3f7fe,true);
        metrics=text(header,"Comparing CPU and GLES 3.0…",15,0xffadc4dd,false);
        LinearLayout footer=group(root,Gravity.BOTTOM);
        mode=text(footer,"Uniform palette",20,0xfff3f7fe,true);
        text(footer,"Drag to bend   ·   Tap to switch palette",15,0xffadc4dd,false);
        surface.setOnTouchListener((view,event)->{
            if(event.getActionMasked()==MotionEvent.ACTION_DOWN) view.setTag(event.getY());
            if(event.getActionMasked()==MotionEvent.ACTION_MOVE) {
                touch[Math.min(pending++,touch.length-1)]=1-2*event.getY()/view.getHeight();
                pending=Math.min(touch.length,pending);
            }
            if(event.getActionMasked()==MotionEvent.ACTION_UP && view.getTag()!=null &&
                    Math.abs((float)view.getTag()-event.getY())<12) {
                scene^=1;
                invalidatePackets();
                mode.setText(scene==0?"Uniform palette":"Matrix texture");
                Log.i(TAG,"switch scene="+scene+" generation="+generation.get());
                view.performClick();
            }
            return true;
        });
        setContentView(root);
    }
    private volatile int failedGeneration=-1;
    private int viewWidth,viewHeight;
    private synchronized void invalidatePackets() {
        generation.incrementAndGet();
        latest.set(null);
    }
    @Override public void onResume() {
        super.onResume();
        backRegistration=NativeBackPreview.attach(this,contentRoot,getIntent().getBooleanExtra("previewBack",false));
        running=true;
        lastNanos=0;
        surface.onResume();
        Choreographer.getInstance().postFrameCallback(this);
    }
    @Override public void onPause() {
        running=false;
        if(backRegistration!=null){backRegistration.remove();backRegistration=null;}
        Choreographer.getInstance().removeFrameCallback(this);
        invalidatePackets();
        surface.queueEvent(()->{
            int remaining=renderer==null?0:renderer.release();
            renderer=null;
            Log.i(TAG,"release generation="+generation.get()+" glObjects="+remaining);
        });
        surface.onPause();
        super.onPause();
    }
    @Override public void onTrimMemory(int level) {
        super.onTrimMemory(level);
        invalidatePackets();
        worker.execute(()->source=null);
    }
    @Override public void onDestroy() {
        invalidatePackets();
        worker.execute(()->{
            source=null;
            Log.i(TAG,"destroy inFlight="+(busy.get()?1:0)+" packets="+(latest.get()==null?0:1));
        });
        worker.shutdown();
        super.onDestroy();
    }
    private byte[] readAsset() throws IOException {
        try(InputStream in=getAssets().open("quadrants.webp"); ByteArrayOutputStream out=new ByteArrayOutputStream()) {
            byte[] temp=new byte[4096];
            for(int n;(n=in.read(temp))!=-1;) out.write(temp,0,n);
            return out.toByteArray();
        }
    }
    @Override public void doFrame(long nanos) {
        if(!running) return;
        if(lastNanos!=0) elapsed+=nanos-lastNanos;
        lastNanos=nanos;
        if(busy.compareAndSet(false,true)) {
            int token=generation.get(),current=scene;
            long us=elapsed/1000;
            float[] batch=Arrays.copyOf(touch,pending);
            touch[0]=touch[pending-1];
            pending=1;
            worker.execute(()->{
                Trace.beginSection("anim.prepare");
                try {
                    if(token!=generation.get()) return;
                    if(source==null) source=readAsset();
                    Packet p=new Packet(token,current,SkinGPU.sample(us,batch,false),SkinGPU.decode(source,us));
                    if(token==generation.get()) {
                        latest.set(p);
                        if(token!=generation.get()) latest.compareAndSet(p,null);
                        else surface.requestRender();
                    }
                } catch(IOException | RuntimeException error) {
                    if(token==generation.get() && failedGeneration!=token) {
                        failedGeneration=token;
                        Log.e(TAG,"prepare failed generation="+token,error);
                        surface.requestRender();
                    }
                } finally {
                    busy.set(false);
                    Trace.endSection();
                }
            });
        }
        Choreographer.getInstance().postFrameCallback(this);
    }
    @Override public void onSurfaceCreated(GL10 gl,EGLConfig config) {
        invalidatePackets();
        renderer=new SkinGPU();
        boolean debug=(getApplicationInfo().flags & android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE)!=0;
        String summary=renderer.create(!verified,debug?getIntent().getIntExtra("paletteSlots",-1):-1);
        if(!verified) runOnUiThread(()->metrics.setText(summary));
        verified=true;
        Log.i(TAG,"created generation="+generation.get()+" glObjects="+renderer.liveObjects());
    }
    @Override public void onSurfaceChanged(GL10 gl,int w,int h) {
        viewWidth=w;viewHeight=h;
        if(renderer!=null) renderer.resize(w,h);
    }
    @Override public synchronized void onDrawFrame(GL10 gl) {
        if(renderer==null) return;
        Trace.beginSection("anim.draw");
        try {
            Packet p=latest.get();
            if(p!=null && p.generation==generation.get()) {
                renderer.draw(p.matrices,p.pixels,p.scene);
                if(lastDrawn!=p.generation) {
                    lastDrawn=p.generation;
                    Log.i(TAG,"draw generation="+lastDrawn+" scene="+p.scene);
                }
            } else if(failedGeneration==generation.get()) AssetFailure.placeholder(viewWidth,viewHeight);
            else renderer.draw(null,null,0);
        } finally {Trace.endSection();}
    }
}
