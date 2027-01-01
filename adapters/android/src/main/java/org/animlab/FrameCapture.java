package org.animlab;

import android.app.Activity;
import android.os.Build;
import android.os.Debug;
import android.os.PowerManager;
import android.util.Log;
import android.opengl.GLES30;
import java.io.File;
import java.io.FileOutputStream;
import java.io.BufferedWriter;
import java.io.OutputStreamWriter;
import java.io.IOException;

/** Fixed-capacity GL-thread recorder. File I/O runs only after the measurement window. */
final class FrameCapture {
    private static native boolean enable();
    private static native long nextId();
    private static native void resolve(long id,long[] times);
    private static final int LAG=8;
    private final Activity activity;
    final boolean reuse;
    private final long warmup,duration;
    private final String token;
    private final long[][] rows;
    private final long[] stamps=new long[2];
    final long[] constraint=new long[1];
    private volatile long pss;
    private volatile int thermal=-1;
    private volatile boolean done;
    private boolean supported;
    private long origin,first;
    private int count,read;
    private float refresh;
    private String driver;
    FrameCapture(Activity activity,String token) {
        this.activity=activity;
        this.token=token;
        reuse=activity.getIntent().getBooleanExtra("reuse",false);
        int seconds=Math.min(120,Math.max(1,activity.getIntent().getIntExtra("duration",60)));
        warmup=Math.min(60,Math.max(1,activity.getIntent().getIntExtra("warmup",15)))*1000000000L;
        duration=seconds*1000000000L;
        rows=new long[(seconds+2)*240][10];
    }
    void cancel() { done=true; }
    private void monitor() {
        PowerManager power=activity.getSystemService(PowerManager.class);
        while(!done) {
            pss=Debug.getPss()*1024;
            if(Build.VERSION.SDK_INT>=29) thermal=Math.max(thermal,power.getCurrentThermalStatus());
            try {Thread.sleep(500);} catch(InterruptedException e) {return;}
        }
    }
    void record(long start,long animation,long constraintNs,SceneGPU gpu,long tick) {
        if(done) return;
        if(origin==0) {
            origin=start;
            supported=enable();
            refresh=activity.getWindowManager().getDefaultDisplay().getRefreshRate();
            driver=GLES30.glGetString(GLES30.GL_RENDERER)+" "+GLES30.glGetString(GLES30.GL_VERSION);
            new Thread(this::monitor,"scene-memory").start();
        }
        if(start-origin<warmup) return;
        if(first==0) first=start;
        if(count==rows.length) {
            cancel();
            Log.e("AnimCapture","frame capacity exceeded");
            return;
        }
        long[] row=rows[count++];
        row[0]=start;
        row[1]=animation+gpu.paletteNs;
        row[2]=constraintNs;
        row[3]=gpu.uploadNs;
        row[4]=gpu.uploadBytes;
        row[5]=pss;
        row[6]=tick;
        row[7]=supported?nextId():-1;
        if(count>LAG) {
            long[] old=rows[read++];
            if(supported) {
                resolve(old[7],stamps);
                old[8]=stamps[0];
                old[9]=stamps[1];
            }
            if(old[0]-first>=duration+50000000L) {
                done=true;
                float endHz=activity.getWindowManager().getDefaultDisplay().getRefreshRate();
                new Thread(()->save(endHz),"scene-write").start();
            }
        }
    }
    private void save(float endHz) {
        File temp=new File(activity.getFilesDir(),token+".tmp");
        try {
            try(BufferedWriter w=new BufferedWriter(new OutputStreamWriter(new FileOutputStream(temp)))) {
                w.write(token+","+reuse+","+supported+","+refresh+","+endHz+","+thermal+","+(first-origin)+","+driver+"\n");
                for(int i=0;i<read;i++) {
                    long[] row=rows[i];
                    for(int j=0;j<row.length;j++) {
                        if(j!=0) w.write(',');
                        w.write(Long.toString(row[j]));
                    }
                    w.newLine();
                }
            }
            if(!temp.renameTo(new File(activity.getFilesDir(),token+".csv"))) throw new IOException("rename");
            Log.i("AnimCapture","saved "+token+" frames="+read+" egl="+supported);
        } catch(IOException e) {Log.e("AnimCapture","output failed",e);}
    }
}
