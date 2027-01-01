package org.animlab;

import android.content.res.AssetManager;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.opengl.GLUtils;
import android.util.Log;
import java.io.IOException;
import java.util.Scanner;
import org.json.JSONArray;
import org.json.JSONObject;
import org.json.JSONException;
import static android.opengl.GLES30.*;

/** A and C share a fitted viewport and premultiplied texture pass. GL thread only. */
final class LabGPU {
    static native int frame(int tick,long[] stamp);
    static native String biped(int tick,int mode,float[] packet,boolean record);
    private final long[] stamp=new long[2];
    String snapshot;
    boolean record;
    int corruptTick=-1;
    String fallback;
    private final AssetManager assets;
    private final int program,rect,mode,viewport,offset;
    private final int[] texture=new int[4];
    private final int[][] patches=new int[60][4];
    private final int[] resident={-1,-1,-1};
    private final long[] lastUse=new long[3];
    private final float[] joints=new float[486];
    private final RobotMesh mesh;
    private final boolean rolling;
    private long counter,uploaded;
    private int last=-1,slot;
    private final int width,height;
    private static final String VERT="""
        #version 300 es
        uniform vec4 rect;
        out vec2 uv;
        void main(){
            uv=vec2(gl_VertexID&1,gl_VertexID>>1);
            vec2 p=rect.xy+uv*rect.zw;
            gl_Position=vec4(2.*p.x-1.,1.-2.*p.y,0.,1.);
        }
        """;
    private static final String FRAG="""
        #version 300 es
        precision highp float;
        uniform highp sampler2D image;
        uniform vec4 viewport;
        uniform ivec2 offset;
        in vec2 uv;
        out vec4 result;
        void main(){
            if(offset.x<0) {
                result=texture(image,uv);
                return;
            }
            // Derive interpolation weights in the full canvas before translating
            // to local patch coordinates. Both layouts now use the same taps.
            vec2 p=(gl_FragCoord.xy-viewport.xy)/viewport.zw;
            vec2 at=vec2(p.x,1.-p.y)*vec2(1264.,2800.)-.5;
            ivec2 i=ivec2(floor(at))-offset;
            vec2 f=fract(at);
            ivec2 hi=textureSize(image,0)-1;
            ivec2 lo=clamp(i,ivec2(0),hi);
            ivec2 next=clamp(i+1,ivec2(0),hi);
            vec4 top=mix(texelFetch(image,lo,0),texelFetch(image,ivec2(next.x,lo.y),0),f.x);
            vec4 bottom=mix(texelFetch(image,ivec2(lo.x,next.y),0),texelFetch(image,next,0),f.x);
            result=mix(top,bottom,f.y);
        }
        """;

    private final ResourceProbe probe;
    LabGPU(AssetManager assets,boolean sequence,boolean rolling,int mode,ResourceProbe probe) {
        this.probe=probe;
        this.assets=assets;
        this.rolling=rolling;
        this.mode=mode;
        width=sequence?1264:1200;
        height=sequence?2800:800;
        if(sequence) {
            try(Scanner s=new Scanner(assets.open("frames/layout.json"),"UTF-8")) {
                JSONArray rows=new JSONObject(s.useDelimiter("\\A").next()).getJSONArray("boxes");
                for(int i=0;i<60;i++) for(int j=0;j<4;j++) patches[i][j]=rows.getJSONArray(i).getInt(j);
            } catch(IOException|JSONException|java.util.NoSuchElementException e) {throw new AssetFailure("frames/layout.json",e);}
        }
        Bitmap background=AssetFailure.decode(assets,sequence?"frames/sky.png":"studio.png",false);
        program=SceneGPU.link(VERT,FRAG);
        rect=glGetUniformLocation(program,"rect");
        viewport=glGetUniformLocation(program,"viewport");
        offset=glGetUniformLocation(program,"offset");
        glActiveTexture(GL_TEXTURE0);
        glGenTextures(texture.length,texture,0);
        glClearColor(.047f,.096f,.17f,1);
        glEnable(GL_BLEND);
        glBlendFunc(GL_ONE,GL_ONE_MINUS_SRC_ALPHA);
        upload(0,background,0);
        if(sequence) {
            mesh=null;
        } else {
            mesh=new RobotMesh(probe);
            for(int i=0;i<2;i++) {
                Bitmap badge=Bitmap.createBitmap(320,160,Bitmap.Config.ARGB_8888);
                Canvas canvas=new Canvas(badge);
                Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);
                p.setColor(0xff102436);
                canvas.drawOval(2,10,318,70,p);
                p.setColor(i==0?0xffff9951:0xff49d8cb);
                p.setTextAlign(Paint.Align.CENTER);
                p.setTextSize(22);
                canvas.drawText(i==0?"STANDARD":"LONG LEG   /   1.2x",160,136,p);
                upload(i+1,badge,0);
            }
        }
    }
    private void upload(int index,Bitmap image,long concurrent) {
        if(probe!=null) probe.texture(index,image,concurrent);
        glBindTexture(GL_TEXTURE_2D,texture[index]);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_LINEAR);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_LINEAR);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_S,GL_CLAMP_TO_EDGE);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_T,GL_CLAMP_TO_EDGE);
        GLUtils.texImage2D(GL_TEXTURE_2D,0,image,0);
        uploaded+=image.getByteCount();
        image.recycle();
    }
    private void image(int index,int x,int y,int w,int h) {
        glBindTexture(GL_TEXTURE_2D,texture[index]);
        glUniform4f(rect,x/(float)width,y/(float)height,w/(float)width,h/(float)height);
        glUniform2i(offset,mesh==null && index!=0?x:-1,y);
        glDrawArrays(GL_TRIANGLE_STRIP,0,4);
    }
    private void comet(int tick,boolean fixed) {
        int id=frame(tick,record?stamp:null);
        int[] p=patches[id];
        long start=System.nanoTime();
        fallback=null;
        int previous=slot;
        if(resident[slot]!=id) {
            slot=0;
            if(rolling) for(int i=0;i<3;i++) {
                if(resident[i]==id) {slot=i;break;}
                if(lastUse[i]<lastUse[slot]) slot=i;
            }
            if(resident[slot]!=id) {
                String path="frames/"+id+".png";
                Bitmap patch;
                try {
                    patch=AssetFailure.decode(assets,path,corruptTick==tick);
                    if(patch.getWidth()!=p[2] || patch.getHeight()!=p[3]) {
                        patch.recycle();
                        throw new AssetFailure(path,new IOException("unexpected dimensions"));
                    }
                } catch(AssetFailure error) {
                    // No upload has occurred. The last slot is owned by this GL generation.
                    slot=previous;
                    if(resident[slot]<0) throw error;
                    fallback=error.getMessage();
                    showResident(patches[resident[slot]]);
                    return;
                }
                // Transparent texels let bilinear filtering cross the crop boundary.
                Bitmap canvas=Bitmap.createBitmap(rolling?width:p[2]+2,rolling?height:p[3]+2,Bitmap.Config.ARGB_8888);
                new Canvas(canvas).drawBitmap(patch,rolling?p[0]:1,rolling?p[1]:1,null);
                long concurrent=patch.getAllocationByteCount();
                patch.recycle();
                upload(slot+1,canvas,concurrent);
                resident[slot]=id;
            }
        }
        if(record) snapshot="{\"frame\":"+resident[slot]+",\"atUs\":\""+stamp[0]+
            "\",\"logicalUs\":\""+stamp[1]+"\",\"cometRect\":["+p[0]+","+p[1]+","+p[2]+","+p[3]+
            "],\"events\":[],\"mask\":[],\"joints\":{}}";
        showResident(p);
        if(last!=tick && (fixed || tick>=23 && tick<=37 || tick==48 || tick==96))
            Log.i("AnimScene","A tick="+tick+" frame="+id+" rolling="+rolling+
                " payload="+uploaded+" decodeSubmitNs="+(System.nanoTime()-start));
    }
    int displayed() {return resident[slot];}
    private void showResident(int[] p) {
        lastUse[slot]=++counter;
        if(rolling) image(slot+1,0,0,width,height);
        else image(slot+1,p[0]-1,p[1]-1,p[2]+2,p[3]+2);
    }
    void draw(int tick,int w,int h,boolean fixed) {
        int vw=Math.min(w,h*width/height),vh=vw*height/width;
        glViewport((w-vw)/2,(h-vh)/2,vw,vh);
        glClear(GL_COLOR_BUFFER_BIT|GL_DEPTH_BUFFER_BIT);
        glUseProgram(program);
        glUniform4f(viewport,(w-vw)/2,(h-vh)/2,vw,vh);
        image(0,0,0,width,height);
        if(mesh==null) comet(tick,fixed);
        else {
            long start=System.nanoTime();
            snapshot=biped(tick,mode,joints,record);
            long solve=System.nanoTime()-start;
            int a=315+(int)(34*joints[480]),b=885+(int)(34*joints[481]);
            image(1,a-160,602,320,160);
            image(2,b-160,602,320,160);
            boolean probe=last!=tick && (fixed || tick%30==0);
            double error=mesh.draw(joints,a,b,probe);
            if(probe) Log.i("AnimScene","C tick="+tick+" root="+joints[480]+","+joints[481]+
                " slip="+joints[482]+" baked="+(int)joints[483]+" run="+(int)joints[484]+
                " steps="+(int)joints[485]+" gpuError="+error+" solveNs="+solve);
        }
        last=tick;
        int error=glGetError();
        if(error!=GL_NO_ERROR) throw new IllegalStateException("lab GLES "+error);
    }
    void release() {
        glUseProgram(0);
        if(mesh!=null) {
            mesh.release();
            biped(0,0,null,false);
        }
        glDeleteProgram(program);
        glDeleteTextures(texture.length,texture,0);
        if(probe!=null) probe.check(program,texture,null);
    }
}
