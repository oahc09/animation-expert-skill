package org.animlab;

import android.content.res.AssetManager;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import static android.opengl.GLES30.*;

/** Only input failures are recoverable. GL and solver errors remain visible to tests. */
final class AssetFailure extends RuntimeException {
    AssetFailure(String path,Throwable cause) { super(path+" "+cause.getMessage(),cause); }

    static Bitmap decode(AssetManager assets,String path,boolean corrupt) {
        try(InputStream stream=corrupt?new ByteArrayInputStream(new byte[]{0}):assets.open(path)) {
            Bitmap image=BitmapFactory.decodeStream(stream);
            if(image==null) throw new IOException("decode failed");
            return image;
        } catch(IOException e) {throw new AssetFailure(path,e);}
    }

    static void placeholder(int width,int height) {
        glDisable(GL_SCISSOR_TEST);
        glClearColor(.09f,.12f,.19f,1);
        glClear(GL_COLOR_BUFFER_BIT|GL_DEPTH_BUFFER_BIT);
        glEnable(GL_SCISSOR_TEST);
        int side=Math.max(1,Math.min(width,height)/14);
        glClearColor(1,.55f,.15f,1);
        for(int i=0;i<2;i++) {
            glScissor((width-side)/2,height/2+(i==0?0:-2*side),side,i==0?3*side:side);
            glClear(GL_COLOR_BUFFER_BIT);
        }
        glDisable(GL_SCISSOR_TEST);
        glClearColor(.047f,.096f,.17f,1);
    }
}
