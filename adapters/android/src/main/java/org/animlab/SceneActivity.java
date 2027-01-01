package org.animlab;

import android.app.Activity;
import android.opengl.GLSurfaceView;
import android.os.Bundle;
import android.util.Log;
import android.view.Choreographer;
import java.io.IOException;
import java.io.InputStream;
import java.io.ByteArrayOutputStream;
import javax.microedition.khronos.egl.EGLConfig;
import javax.microedition.khronos.opengles.GL10;

/** All four cases support continuous playback and fixed checkpoints on the GL thread. */
public final class SceneActivity extends Activity implements GLSurfaceView.Renderer,Choreographer.FrameCallback {
    static { System.loadLibrary("animlab"); }
    static native void reset(byte[] rig,boolean continuous);
    static native String step(long us,float[] packet,long[] constraint,boolean record);
    private String snapshot,transition;
    private boolean pending;
    private int faultTick=-1;
    private String failure,action,unavailable;
    private boolean degraded;
    private FrameCapture capture;
    private final FrameBudget budget=new FrameBudget();
    private volatile long vsync;
    private boolean budgetTest,adaptivePolicy;
    private final PacingPolicy pacing=new PacingPolicy();
    private volatile int adaptiveLevel;
    private long nextThermalQuery;
    private int thermalStatus=-1;
    private ResourceProbe probe;
    private PixelCapture pixels;
    private boolean probing;
    private boolean reuse,checkedReuse;
    private GLSurfaceView surface;
    private SceneGPU gpu;
    private LabGPU lab;
    private String scene;
    private boolean standalone,rolling,recreated;
    private volatile boolean ready;
    private int period,mode;
    private byte[] rig;
    private final float[] packet=new float[68];
    private long previous,elapsed;
    private volatile long requested;
    private long drawn=-1,logical,delivered=-1;
    private volatile int generation;
    private int fixed,uploaded;
    private boolean mixed,crystal,playing=true;

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        scene=getIntent().getStringExtra("scene");
        if(!"A".equals(scene) && !"B".equals(scene) && !"C".equals(scene)) scene="D";
        standalone="A".equals(scene) || "C".equals(scene);
        if("C".equals(scene))
            setRequestedOrientation(android.content.pm.ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE);
        period="A".equals(scene)?97:"C".equals(scene)?121:211;
        rolling=getIntent().getBooleanExtra("rolling",false);
        String disable=getIntent().getStringExtra("disable");
        mode="ik".equals(disable)?1:"root".equals(disable)?2:"compression".equals(disable)?3:0;
        mixed="D".equals(scene);
        adaptivePolicy=getIntent().getBooleanExtra("adaptivePolicy",false);
        crystal=mixed && !getIntent().getBooleanExtra("hideCrystal",false);
        fixed=getIntent().getIntExtra("tick",-1);
        if(fixed<0 || fixed>=period) fixed=-1;
        probing=fixed>=0 && getIntent().getBooleanExtra("resources",false) &&
            (getApplicationInfo().flags & android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE)!=0;
        reuse=getIntent().getBooleanExtra("reuse",false);
        String token=getIntent().getStringExtra("capture");
        if(crystal && fixed<0 && token!=null && token.matches("bench[0-9a-f]{16}") &&
                (getApplicationInfo().flags & android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE)!=0)
            capture=new FrameCapture(this,token);
        if(saved!=null) {
            elapsed=saved.getLong("elapsed");
            recreated=saved.getBoolean("recreated");
            generation=saved.getInt("generation");
            fixed=saved.getInt("checkpoint",fixed);
            transition=saved.getString("transition");
            delivered=saved.getLong("delivered",-1);
        }
        if(!standalone) try(InputStream in=getAssets().open("lamb.json"); ByteArrayOutputStream out=new ByteArrayOutputStream()) {
            byte[] data=new byte[2048];
            for(int n;(n=in.read(data))!=-1;) out.write(data,0,n);
            rig=out.toByteArray();
        } catch(IOException e) { Log.e("AnimScene","lamb.json unavailable",e); }
        surface=new GLSurfaceView(this);
        surface.setEGLContextClientVersion(3);
        surface.setEGLConfigChooser(8,8,8,8,16,0);
        String key=getIntent().getStringExtra("pixels");
        int end=getIntent().getIntExtra("end",fixed);
        if(fixed>=0 && end>=fixed && end<period && !probing && !reuse &&
                key!=null && key.matches("[0-9a-f]{16}") &&
                (getApplicationInfo().flags & android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE)!=0) {
            faultTick=getIntent().getIntExtra("faultTick",-1);
            budgetTest=mixed && getIntent().getBooleanExtra("budgetTest",false);
            pixels=new PixelCapture(getCacheDir(),key,scene,fixed,end,saved!=null);
            surface.getHolder().setFixedSize(pixels.width,pixels.height);
        }
        requested=fixed>=0?fixed:elapsed*30/1000000000L;
        surface.setRenderer(this);
        surface.setRenderMode(GLSurfaceView.RENDERMODE_WHEN_DIRTY);
        if(capture==null) surface.setOnClickListener(v->{
            playing=!playing;
            previous=0;
            surface.queueEvent(budget::resetInterval);
        });
        setContentView(surface);
        if(standalone && android.os.Build.VERSION.SDK_INT>=30) {
            android.view.WindowInsetsController bars=getWindow().getInsetsController();
            if(bars!=null) {
                bars.hide(android.view.WindowInsets.Type.systemBars());
                bars.setSystemBarsBehavior(android.view.WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
            }
        }
    }
    @Override public void onSaveInstanceState(Bundle out) {
        out.putLong("elapsed",elapsed);
        out.putBoolean("recreated",recreated);
        out.putInt("generation",generation);
        if(pixels!=null) {
            out.putInt("checkpoint",(int)requested);
            out.putString("transition",transition);
            out.putLong("delivered",delivered);
        }
        super.onSaveInstanceState(out);
    }
    @Override public void onResume() {
        super.onResume();
        pacing.visible(true);
        previous=0;
        surface.onResume();
        if(fixed<0) Choreographer.getInstance().postFrameCallback(this);
    }
    @Override public void onPause() {
        if(capture!=null) capture.cancel();
        pacing.visible(false);
        Choreographer.getInstance().removeFrameCallback(this);
        surface.queueEvent(()->{
            budget.resetInterval();
            release("pause");
            reset(null,mixed);
            ready=false;
            drawn=-1;
        });
        surface.onPause();
        super.onPause();
    }
    @Override public void onTrimMemory(int level) {
        super.onTrimMemory(level);
        if(capture!=null) capture.cancel();
        if(surface!=null) surface.queueEvent(()->{
            if(gpu!=null || lab!=null) {
                release("trim"+level);
                if(pixels!=null && pending) {
                    transition="trim";
                    pending=false;
                }
                surface.requestRender();
            }
        });
    }
    @Override public void doFrame(long ns) {
        if(standalone && !ready) {
            previous=0;
            surface.requestRender();
            Choreographer.getInstance().postFrameCallback(this);
            return;
        }
        if(previous!=0 && playing) elapsed+=ns-previous;
        previous=ns;
        vsync=ns;
        requested=elapsed*30/1000000000L;
        if("A".equals(scene) && requested>=48 && !recreated) {
            recreated=true;
            elapsed=1600000000L;
            requested=48;
            Log.i("AnimScene","A recreate tick="+requested);
            recreate();
            return;
        }
        boolean present=playing;
        if(adaptivePolicy && mixed && capture==null && fixed<0) {
            long now=Math.max(ns,System.nanoTime());
            if(android.os.Build.VERSION.SDK_INT>=29 && now>=nextThermalQuery) {
                android.os.PowerManager pm=(android.os.PowerManager)getSystemService(POWER_SERVICE);
                thermalStatus=pm==null?-1:pm.getCurrentThermalStatus();
                nextThermalQuery=now+1_000_000_000L;
            }
            float hz=getWindowManager().getDefaultDisplay().getRefreshRate();
            PacingPolicy.Decision d=pacing.frame(ns,now,hz>=1 && hz<=1000?hz:60,playing,thermalStatus,true);
            if(adaptiveLevel!=d.level) Log.i("AnimScene","adaptive level="+d.level+" periodNs="+d.periodNs+" callbackMissedPeriods="+d.missedCallbackPeriods);
            adaptiveLevel=d.level;present=playing && d.draw;
        }
        if(present) surface.requestRender();
        Choreographer.getInstance().postFrameCallback(this);
    }
    private void release(String cause) {
        if(lab!=null) {
            lab.release();
            lab=null;
            Log.i("AnimScene","released generation="+generation);
        }
        if(gpu!=null) {
            gpu.release();
            gpu=null;
            Log.i("AnimScene","released generation="+generation);
        }
        if(probe!=null) {
            probe.released(generation,cause);
            probe=null;
        }
    }
    private void create() {
        if(probing) probe=new ResourceProbe();
        if(standalone) {
            ready=false;
            lab=new LabGPU(getAssets(),"A".equals(scene),rolling,mode,probe);
            lab.record=pixels!=null;
            lab.corruptTick=faultTick;
            Log.i("AnimScene","created generation="+(++generation)+" scene="+scene);
            return;
        }
        gpu=new SceneGPU(getAssets(),mixed,crystal,probe);
        Log.i("AnimScene","created generation="+(++generation)+" scene="+(mixed?"D":"B")+
            " bones2d=20 vertices="+(crystal?10000:0)+" bones3d="+(crystal?64:0));
    }
    @Override public void onSurfaceCreated(GL10 gl,EGLConfig config) {
        drawn=-1;
        unavailable=null;
        try {create();}
        catch(AssetFailure error) {unavailable=error.getMessage();}
    }
    private int width,height;
    @Override public void onSurfaceChanged(GL10 gl,int w,int h) {
        width=w;height=h;
    }
    @Override public void onDrawFrame(GL10 gl) {
        if(pending || (pixels!=null && (width!=pixels.width || height!=pixels.height))) return;
        long target=requested;
        failure=unavailable;
        action="placeholder";
        if(failure==null) {
            try {
                render(target);
                if(lab!=null && lab.fallback!=null) {
                    failure=lab.fallback;
                    action="last-valid";
                }
            } catch(AssetFailure error) {
                failure=error.getMessage();
                if(lab==null && gpu==null) unavailable=failure;
            }
        }
        if(failure!=null) {
            if(capture!=null) capture.cancel();
            if("placeholder".equals(action)) AssetFailure.placeholder(width,height);
            if(!degraded) Log.e("AnimScene","asset generation="+generation+" tick="+target+
                " action="+action+" reason="+failure);
            degraded=true;
            ready=true;
        } else if(degraded) {
            Log.i("AnimScene","asset restored generation="+generation+" tick="+target);
            degraded=false;
        }
        if(pixels!=null) {
            int next=pixels.save((int)target,width,height,checkpoint((int)target));
            transition=null;
            if(next>=0) {
                requested=next;
                if(("A".equals(scene) && next==48) || (mixed && next==150)) {
                    pending=true;
                    transition=mixed?"recreate":"surface";
                    runOnUiThread(this::recreate);
                } else if(mixed && next==105) {
                    pending=true;
                    runOnUiThread(()->onTrimMemory(TRIM_MEMORY_RUNNING_LOW));
                } else surface.requestRender();
            } else pending=true;
        }
    }
    private org.json.JSONObject checkpoint(int tick) {
        try {
            if(failure!=null) return new org.json.JSONObject().put("failure",failure)
                .put("action",action).put("generation",generation)
                .put("frame","last-valid".equals(action)?lab.displayed():-1);
            org.json.JSONObject row=new org.json.JSONObject(standalone?lab.snapshot:snapshot);
            row.put("generation",generation).put("uploadedGeneration",uploaded).put("dispose","keep");
            if(!standalone) {
                gpu.describe(row);
                row.put("atUs",Long.toString((tick*1000000L+29)/30)).put("logicalUs",Long.toString(logical));
            }
            String event=transition;
            if("A".equals(scene) && tick==24) event="reverse";
            if("A".equals(scene) && tick==36) event="seek";
            if(mixed && tick==45) event="pause";
            if(mixed && tick==60) event="resume";
            if(event!=null) {
                org.json.JSONArray all=new org.json.JSONArray().put(event),events=row.getJSONArray("events");
                for(int j=0;j<events.length();j++) all.put(events.get(j));
                row.put("events",all);
            }
            return row;
        } catch(org.json.JSONException e) { throw new IllegalStateException(e); }
    }
    private void render(long target) {
        if(standalone) {
            if(lab==null) create();
            int tick=(int)(target%period);
            if(probe!=null && uploaded!=generation && "A".equals(scene))
                for(int i=Math.max(0,tick-2);i<tick;i++) lab.draw(i,width,height,true);
            lab.draw(tick,width,height,fixed>=0);
            ready=true;
            if(uploaded!=generation) {
                uploaded=generation;
                if(probe!=null) probe.draw(generation,tick,width,height);
                Log.i("AnimScene","draw generation="+uploaded+" tick="+tick+" scene="+scene);
            }
            return;
        }
        if(gpu==null) create();
        long start=capture==null?0:System.nanoTime(),constraintNs=0;
        if(target-drawn>211) drawn=target-target%211-1;
        while(drawn<target) {
            int i=(int)(++drawn%211);
            if(i==0) {
                try {
                    if(rig==null) throw new IllegalArgumentException("missing file");
                    byte[] input=target==faultTick?"{\"version\":99}".getBytes(java.nio.charset.StandardCharsets.UTF_8):rig;
                    reset(input,mixed);
                } catch(IllegalArgumentException error) {
                    drawn=-1;
                    AssetFailure problem=new AssetFailure("lamb.json",error);
                    if(target!=faultTick) unavailable=problem.getMessage();
                    throw problem;
                }
            }
            long at=(i*1000000L+29)/30;
            logical=mixed?at-Math.max(0,Math.min(500000,at-1500000)):at;
            boolean record=pixels!=null && drawn==target;
            String events=step(logical,packet,capture==null?null:capture.constraint,record);
            if(record) {snapshot=events;events=null;}
            if(capture!=null) constraintNs+=capture.constraint[0];
            // Reconstructing a lost native pose must not deliver old events a second time.
            if(capture==null && drawn>delivered && (events!=null || i%15==0 || i==1 || fixed==i))
                Log.i("AnimScene","tick="+i+" us="+logical+" frame="+(int)packet[43]+
                    " tipL="+packet[8]+","+packet[9]+" eye="+(int)packet[41]+
                    " mint="+(int)packet[42]+" events="+events+" generation="+generation);
            delivered=Math.max(delivered,drawn);
        }
        long animation=capture==null?0:System.nanoTime()-start;
        int level=0;
        // Keep benchmark load and ordinary fixed checkpoints at full quality.
        if(budgetTest) level=budget.sample(target<75?25000000L:15000000L,target);
        else if(mixed && fixed<0 && capture==null) level=adaptivePolicy?adaptiveLevel:budget.frame(vsync,target);
        gpu.draw(packet,logical,width,height,capture!=null,reuse,level);
        if(capture!=null) capture.record(start,animation,constraintNs,gpu,target);
        if(uploaded!=generation) {
            uploaded=generation;
            if(probe!=null) probe.draw(generation,fixed,width,height);
            Log.i("AnimScene","draw generation="+uploaded+" tick="+(target%211)+" us="+logical);
            if(fixed>=0 && reuse) {
                checkedReuse=false;
                surface.requestRender();
            }
        } else if(fixed>=0 && reuse && !checkedReuse) {
            checkedReuse=true;
            Log.i("AnimScene","reuse generation="+uploaded+" tick="+target+" bytes="+gpu.uploadBytes);
        }
    }
}
