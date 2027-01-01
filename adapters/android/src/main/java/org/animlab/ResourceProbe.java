package org.animlab;

import android.graphics.Bitmap;
import android.os.Debug;
import android.util.Log;
import java.nio.ByteBuffer;
import java.util.zip.CRC32;
import static android.opengl.GLES30.*;

/** Fixed-tick diagnostics only. Count application payloads separately from process PSS. */
final class ResourceProbe {
    private final long[] textures=new long[4];
    private long decodePeak,uploadPeak,submitted,buffers;
    private int remaining,streamBytes;
    void texture(int slot,Bitmap image,long concurrent) {
        long bytes=image.getByteCount();
        textures[slot]=bytes;
        decodePeak=Math.max(decodePeak,image.getAllocationByteCount()+concurrent);
        upload(bytes);
    }
    void buffer(int target,boolean sent) {
        int[] bytes=new int[1];
        glGetBufferParameteriv(target,GL_BUFFER_SIZE,bytes,0);
        if(target==GL_ARRAY_BUFFER) {
            buffers-=streamBytes;
            streamBytes=bytes[0];
        }
        buffers+=bytes[0];
        if(sent) upload(bytes[0]);
    }
    void upload(long bytes) {
        submitted+=bytes;
        uploadPeak=Math.max(uploadPeak,bytes);
    }
    void check(int program,int[] tex,int[] buf) {
        if(program!=0 && glIsProgram(program)) remaining++;
        if(tex!=null) for(int t:tex) if(glIsTexture(t)) remaining++;
        if(buf!=null) for(int b:buf) if(glIsBuffer(b)) remaining++;
    }
    private String memory() {
        Debug.MemoryInfo info=new Debug.MemoryInfo();
        Debug.getMemoryInfo(info);
        Runtime rt=Runtime.getRuntime();
        return " pss="+info.getTotalPss()*1024L+" javaHeap="+(rt.totalMemory()-rt.freeMemory())+
            " nativeHeap="+Debug.getNativeHeapAllocatedSize()+" sharedDirty="+info.getTotalSharedDirty()*1024L+
            " sharedClean="+info.getTotalSharedClean()*1024L+" graphicsKiB="+info.getMemoryStat("summary.graphics");
    }
    void draw(int generation,int tick,int w,int h) {
        glFinish();
        String sample=memory();
        long bytes=0;
        for(long size:textures) bytes+=size;
        // A narrow strip bounds diagnostic memory and excludes readback from payload totals.
        CRC32 crc=new CRC32();
        ByteBuffer strip=ByteBuffer.allocateDirect(w*4*32);
        for(int y=0;y<h;y+=32) {
            int rows=Math.min(32,h-y);
            strip.clear();
            strip.limit(w*4*rows);
            glReadPixels(0,y,w,rows,GL_RGBA,GL_UNSIGNED_BYTE,strip);
            strip.rewind();
            crc.update(strip);
        }
        Log.i("AnimResources","draw gen="+generation+" tick="+tick+" w="+w+" h="+h+
            " crc="+crc.getValue()+" textures="+bytes+" buffers="+buffers+" decodePeak="+decodePeak+
            " uploadPeak="+uploadPeak+" submitted="+submitted+sample+" error="+glGetError());
    }
    void released(int generation,String cause) {
        glFinish();
        Log.i("AnimResources","release gen="+generation+" cause="+cause+" remaining="+remaining+
                memory()+" error="+glGetError());
    }
}
