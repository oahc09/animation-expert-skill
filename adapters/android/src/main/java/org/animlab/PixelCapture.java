package org.animlab;

import android.graphics.Bitmap;
import android.util.Log;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import static android.opengl.GLES30.*;

/** Debug-only readback before SurfaceFlinger scales the window. PNG rows start at GL bottom. */
final class PixelCapture {
    final int width,height;
    private final String token;
    private final File directory;
    private final ByteBuffer rgba;
    private final Bitmap image;
    private final int end;
    private int next;
    private boolean append;

    PixelCapture(File cache,String token,String scene,int first,int end,boolean resume) {
        append=resume;
        width=scene.equals("A")?1264:scene.equals("C")?1200:768;
        height=scene.equals("A")?2800:scene.equals("C")?800:960;
        this.token=token;
        next=first;
        this.end=end;
        directory=new File(cache,"gpu-"+scene);
        if(!directory.isDirectory() && !directory.mkdir()) throw new IllegalStateException("GPU capture cache");
        rgba=ByteBuffer.allocateDirect(width*height*4);
        image=Bitmap.createBitmap(width,height,Bitmap.Config.ARGB_8888);
        image.setPremultiplied(false);
    }

    int save(int tick,int w,int h,org.json.JSONObject row) {
        if(tick!=next || w!=width || h!=height) return -1;
        rgba.clear();
        glReadPixels(0,0,w,h,GL_RGBA,GL_UNSIGNED_BYTE,rgba);
        int error=glGetError();
        if(error!=GL_NO_ERROR) throw new IllegalStateException("readback "+error);
        rgba.rewind();
        image.copyPixelsFromBuffer(rgba);
        try(FileOutputStream stream=new FileOutputStream(new File(directory,tick+".png"))) {
            if(!image.compress(Bitmap.CompressFormat.PNG,100,stream)) throw new IOException("PNG");
        } catch(IOException e) { throw new IllegalStateException(e); }
        try(FileOutputStream stream=new FileOutputStream(new File(directory,"trace.jsonl"),append)) {
            row.put("token",token).put("tick",tick);
            stream.write((row.toString()+"\n").getBytes(java.nio.charset.StandardCharsets.UTF_8));
            append=true;
        } catch(IOException|org.json.JSONException e) { throw new IllegalStateException(e); }
        if(++next<=end) return next;
        image.recycle();
        Log.i("AnimPixels",token+" done "+end+" "+w+"x"+h);
        return -1;
    }
}
