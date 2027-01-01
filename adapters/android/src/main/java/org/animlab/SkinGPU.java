package org.animlab;

import android.util.Log;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.FloatBuffer;
import java.util.Locale;
import static android.opengl.GLES30.*;

final class SkinGPU {
    static { System.loadLibrary("animlab"); }
    static native float[] sample(long us, float[] input, boolean reference);
    static native byte[] decode(byte[] webp, long us);
    static native int path(int bones, int vectors, int textureSize, int vertexUnits);
    static native float[] vertices();

    private static final String VERT = """
        #version 300 es
        precision highp float;
        layout(location=0) in vec3 point;
        layout(location=1) in vec4 weights;
        layout(location=2) in uvec4 joints;
        layout(location=3) in vec3 accumulated;
        uniform ivec2 windowBones;
        uniform vec2 projection;
        uniform mat4 palette[4];
        uniform highp sampler2D bones;
        uniform int mode;
        out vec3 skinned;
        out vec2 uv;
        mat4 joint(int i) {
            if (mode==3) {
                int j=i-windowBones.x;
                if(j<0 || j>=windowBones.y) return mat4(0.);
                return palette[j];
            }
            if (mode==0) return palette[i];
            return mat4(texelFetch(bones,ivec2(0,i),0),texelFetch(bones,ivec2(1,i),0),
                        texelFetch(bones,ivec2(2,i),0),texelFetch(bones,ivec2(3,i),0));
        }
        void main() {
            // Explicit terms keep all four texture fetches on the API 37 emulator.
            vec4 p=vec4(point,1.0);
            vec4 v=vec4(accumulated,0.);
            if(mode!=2) v+=weights.x*(joint(int(joints.x))*p)
                  +weights.y*(joint(int(joints.y))*p)
                  +weights.z*(joint(int(joints.z))*p)
                  +weights.w*(joint(int(joints.w))*p);
            skinned=v.xyz;
            uv=vec2(point.x/1.6+0.5,float(gl_VertexID%2));
            gl_Position=vec4(v.xy*projection,0.0,1.0);
        }
        """;
    private static final String FRAG = """
        #version 300 es
        precision highp float;
        in vec2 uv;
        uniform sampler2D frame;
        out vec4 color;
        void main() {
            vec3 ink=mix(vec3(0.13,0.91,0.87),vec3(0.44,0.34,1.0),smoothstep(0.0,1.0,uv.x));
            vec4 image=texture(frame,uv);
            float band=0.5+0.5*cos(uv.y*37.699);
            float rim=smoothstep(0.44,0.5,abs(uv.y-0.5));
            color=vec4(mix(ink*(0.7+0.3*band),image.rgb,0.28*image.a)+rim*0.32,1.0);
        }
        """;

    private final int[] buffers=new int[2], textures=new int[2];
    private final int[] scratch=new int[2];
    private int windowBones,capacity;
    private boolean finishFeedback;
    private float[] geometry;
    private FloatBuffer positions;
    private static final int UNIFORM=0,TEXTURE=1,CPU=2,BATCH=3;
    private static int select(int vectors,int size,int units) {
        int direct=path(4,vectors,size,units);
        return direct==CPU && vectors>=8?BATCH:direct;
    }
    private int program, count, projection, mode, matrices, selected;
    private final FloatBuffer palette=direct(64*4).asFloatBuffer();
    private final ByteBuffer image=direct(128*128*4);
    private static ByteBuffer direct(int size) {
        return ByteBuffer.allocateDirect(size).order(ByteOrder.nativeOrder());
    }
    static int compile(int type,String source) {
        int id=glCreateShader(type);
        glShaderSource(id,source);
        glCompileShader(id);
        int[] ok=new int[1];
        glGetShaderiv(id,GL_COMPILE_STATUS,ok,0);
        if(ok[0]==0) throw new IllegalStateException(glGetShaderInfoLog(id));
        return id;
    }
    private static int limit(int type) {
        int[] value=new int[1];
        glGetIntegerv(type,value,0);
        return value[0];
    }
    private static void check() {
        int error=glGetError();
        if(error!=GL_NO_ERROR) throw new IllegalStateException("GL error "+error);
    }
    String create(boolean verify,int forcedSlots) {
        finishFeedback=glGetString(GL_RENDERER).contains("SwiftShader");
        int vectors=limit(GL_MAX_VERTEX_UNIFORM_VECTORS);
        int size=limit(GL_MAX_TEXTURE_SIZE), units=limit(GL_MAX_VERTEX_TEXTURE_IMAGE_UNITS);
        selected=select(vectors,size,units);
        capacity=Math.max(0,(vectors-4)/4);
        if(forcedSlots>=0 && forcedSlots<=4) {
            capacity=Math.min(capacity,forcedSlots);
            selected=select(capacity*4+4,size,0);
        }
        Log.i("AnimLab","renderer="+glGetString(GL_RENDERER)+" vectors="+vectors+
            " textureSize="+size+" vertexUnits="+units+" path="+selected+" available="+capacity+
            " forced="+forcedSlots+" reassess=surface");
        int vs=compile(GL_VERTEX_SHADER,VERT), fs=compile(GL_FRAGMENT_SHADER,FRAG);
        program=glCreateProgram();
        glAttachShader(program,vs);
        glAttachShader(program,fs);
        glTransformFeedbackVaryings(program,new String[]{"skinned"},GL_INTERLEAVED_ATTRIBS);
        glLinkProgram(program);
        glDeleteShader(vs);
        glDeleteShader(fs);
        int[] ok=new int[1];
        glGetProgramiv(program,GL_LINK_STATUS,ok,0);
        if(ok[0]==0) throw new IllegalStateException(glGetProgramInfoLog(program));
        glUseProgram(program);
        projection=glGetUniformLocation(program,"projection");
        mode=glGetUniformLocation(program,"mode");
        matrices=glGetUniformLocation(program,"palette[0]");
        windowBones=glGetUniformLocation(program,"windowBones");
        glUniform1i(glGetUniformLocation(program,"bones"),0);
        glUniform1i(glGetUniformLocation(program,"frame"),1);
        glGenTextures(2,textures,0);
        for(int i=0;i<2;i++) {
            glActiveTexture(GL_TEXTURE0+i);
            glBindTexture(GL_TEXTURE_2D,textures[i]);
            glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_NEAREST);
            glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_NEAREST);
            glTexStorage2D(GL_TEXTURE_2D,1,i==0?GL_RGBA32F:GL_RGBA8,i==0?4:128,i==0?4:128);
        }
        geometry=vertices();
        count=geometry.length/7;
        glGenBuffers(2,buffers,0);
        glBindBuffer(GL_ARRAY_BUFFER,buffers[0]);
        FloatBuffer data=direct(geometry.length*4).asFloatBuffer();
        data.put(geometry).rewind();
        glBufferData(GL_ARRAY_BUFFER,geometry.length*4,data,GL_STATIC_DRAW);
        glEnableVertexAttribArray(0);
        glEnableVertexAttribArray(1);
        glVertexAttribPointer(0,3,GL_FLOAT,false,28,0);
        glVertexAttribPointer(1,4,GL_FLOAT,false,28,12);
        glVertexAttribI4ui(2,0,1,2,3);
        glBindBuffer(GL_TRANSFORM_FEEDBACK_BUFFER,buffers[1]);
        glBufferData(GL_TRANSFORM_FEEDBACK_BUFFER,count*12,null,GL_STREAM_READ);
        check();
        if(!verify) return "Surface restored";
        double worst=0;
        // Exercise capacity boundaries on the same hardware, without changing device limits.
        int[] budgets={20,16,16,8,4,20};
        int[] routes={UNIFORM,TEXTURE,BATCH,BATCH,CPU,UNIFORM};
        double[] errors=new double[routes.length];
        glEnable(GL_RASTERIZER_DISCARD);
        for(int i=0;i<100;i++) {
            float[] expected=sample(i*33333L,null,true);
            for(int k=0;k<routes.length;k++) {
                int m=select(budgets[k],size,k==1?units:0);
                if(m!=routes[k]) throw new IllegalStateException("palette route "+k);
                prepare(expected,m,(budgets[k]-4)/4);
                glBindBufferBase(GL_TRANSFORM_FEEDBACK_BUFFER,0,buffers[1]);
                glBeginTransformFeedback(GL_POINTS);
                glDrawArrays(GL_POINTS,0,count);
                glEndTransformFeedback();
                ByteBuffer read=(ByteBuffer)glMapBufferRange(GL_TRANSFORM_FEEDBACK_BUFFER,0,count*12,GL_MAP_READ_BIT);
                if(read==null) throw new IllegalStateException("GPU readback failed");
                FloatBuffer values=read.order(ByteOrder.nativeOrder()).asFloatBuffer();
                for(int j=0;j<count;j++) {
                    double e=0;
                    for(int c=0;c<3;c++) {
                        double diff=values.get()-expected[64+j*3+c];
                        e+=diff*diff;
                    }
                    errors[k]=Math.max(errors[k],Math.sqrt(e));
                }
                if(!glUnmapBuffer(GL_TRANSFORM_FEEDBACK_BUFFER)) throw new IllegalStateException("invalid feedback");
                glBindBufferBase(GL_TRANSFORM_FEEDBACK_BUFFER,0,0);
                check();
            }
        }
        glDisable(GL_RASTERIZER_DISCARD);
        releaseScratch();
        for(int k=0;k<routes.length;k++) {
            worst=Math.max(worst,errors[k]);
            Log.i("AnimLab","capacity test="+k+" slots="+((budgets[k]-4)/4)+" route="+routes[k]+
                " samples=100 vertices="+count+" error="+errors[k]);
        }
        String result=String.format(Locale.US,"100 samples  /  %d vertices  /  %.3g m",count,worst);
        Log.i("AnimLab","feedback uniform+texture "+result);
        if(!(worst<=1e-4)) {
            Log.e("AnimLab","feedback FAILED "+result);
            return "FAILED   "+result;
        }
        return result;
    }
    private void input(int buffer) {
        if(buffer==0) {
            glDisableVertexAttribArray(3);
            glVertexAttrib3f(3,0,0,0);
        } else {
            glBindBuffer(GL_ARRAY_BUFFER,buffer);
            glEnableVertexAttribArray(3);
            glVertexAttribPointer(3,3,GL_FLOAT,false,12,0);
        }
    }
    private void releaseScratch() {
        input(0);
        glDeleteBuffers(2,scratch,0);
        for(int buffer:scratch) if(glIsBuffer(buffer)) throw new IllegalStateException("retained skin buffer");
        scratch[0]=scratch[1]=0;
    }
    private void prepare(float[] data,int path,int slots) {
        input(0);
        glUniform1i(mode,path);
        if(path==UNIFORM) glUniformMatrix4fv(matrices,4,false,data,0);
        else if(path==TEXTURE) {
            glActiveTexture(GL_TEXTURE0);
            palette.clear();
            palette.put(data,0,64).rewind();
            glTexSubImage2D(GL_TEXTURE_2D,0,0,0,4,4,GL_RGBA,GL_FLOAT,palette);
        } else if(path==CPU) {
            if(positions==null) positions=direct(count*12).asFloatBuffer();
            positions.clear();
            for(int v=0;v<geometry.length;v+=7) for(int axis=0;axis<3;axis++) {
                double sum=0;
                for(int j=0;j<4;j++) {
                    int b=j*16+axis;
                    sum+=geometry[v+3+j]*(data[b]*geometry[v]+data[b+4]*geometry[v+1]+
                            data[b+8]*geometry[v+2]+data[b+12]);
                }
                positions.put((float)sum);
            }
            positions.flip();
            if(scratch[0]==0) glGenBuffers(1,scratch,0);
            glBindBuffer(GL_ARRAY_BUFFER,scratch[0]);
            glBufferData(GL_ARRAY_BUFFER,count*12,positions,GL_STREAM_DRAW);
            input(scratch[0]);
        } else {
            // Every ribbon vertex can use all four bones. Accumulate partial sums
            // per vertex between windows, then rasterize the strip only once.
            if(slots<1) throw new IllegalArgumentException("empty palette window");
            boolean discard=glIsEnabled(GL_RASTERIZER_DISCARD);
            if(!discard) glEnable(GL_RASTERIZER_DISCARD);
            for(int first=0,pass=0;first<4;first+=slots,pass++) {
                int length=Math.min(slots,4-first);
                glUniform2i(windowBones,first,length);
                glUniformMatrix4fv(matrices,length,false,data,16*first);
                if(first+length==4) break;
                int index=pass%2;
                if(scratch[index]==0) {
                    glGenBuffers(1,scratch,index);
                    glBindBuffer(GL_ARRAY_BUFFER,scratch[index]);
                    glBufferData(GL_ARRAY_BUFFER,count*12,null,GL_STREAM_COPY);
                }
                glBindBuffer(GL_ARRAY_BUFFER,0);
                glBindBufferBase(GL_TRANSFORM_FEEDBACK_BUFFER,0,scratch[index]);
                glBeginTransformFeedback(GL_POINTS);
                glDrawArrays(GL_POINTS,0,count);
                glEndTransformFeedback();
                // Wait for the feedback producer before consuming this buffer as an attribute.
                int status=GL_ALREADY_SIGNALED;
                if(finishFeedback) {
                    // Emulator translation can signal a fence before the next pass sees the writes.
                    glFinish();
                } else {
                    long fence=glFenceSync(GL_SYNC_GPU_COMMANDS_COMPLETE,0);
                    status=glClientWaitSync(fence,GL_SYNC_FLUSH_COMMANDS_BIT,50000000L);
                    glDeleteSync(fence);
                }
                glBindBufferBase(GL_TRANSFORM_FEEDBACK_BUFFER,0,0);
                if(status!=GL_ALREADY_SIGNALED && status!=GL_CONDITION_SATISFIED) {
                    if(!discard) glDisable(GL_RASTERIZER_DISCARD);
                    if(discard) throw new IllegalStateException("feedback batch sync failed");
                    Log.e("AnimLab","batch sync failed, using CPU until surface recreation");
                    selected=CPU;
                    prepare(data,CPU,0);
                    return;
                }
                input(scratch[index]);
            }
            if(!discard) glDisable(GL_RASTERIZER_DISCARD);
        }
    }
    void resize(int w,int h) {
        glViewport(0,0,w,h);
        float side=Math.min(w,h);
        glUniform2f(projection,side/w,side/h);
    }
    void draw(float[] packet,byte[] pixels,int scene) {
        glClearColor(.04f,.075f,.13f,1);
        glClear(GL_COLOR_BUFFER_BIT);
        if(packet==null) return;
        prepare(packet,scene==0 || selected>=CPU?selected:TEXTURE,capacity);
        glActiveTexture(GL_TEXTURE1);
        image.clear();
        image.put(pixels).rewind();
        glTexSubImage2D(GL_TEXTURE_2D,0,0,0,128,128,GL_RGBA,GL_UNSIGNED_BYTE,image);
        glDrawArrays(GL_TRIANGLE_STRIP,0,count);
        check();
    }
    int liveObjects() {
        int count=glIsProgram(program)?1:0;
        for(int buffer:buffers) if(glIsBuffer(buffer)) count++;
        for(int buffer:scratch) if(glIsBuffer(buffer)) count++;
        for(int texture:textures) if(glIsTexture(texture)) count++;
        return count;
    }
    int release() {
        if(program==0) return 0;
        glBindBufferBase(GL_TRANSFORM_FEEDBACK_BUFFER,0,0);
        releaseScratch();
        glDeleteBuffers(2,buffers,0);
        glDeleteTextures(2,textures,0);
        glUseProgram(0);
        glDeleteProgram(program);
        int remaining=liveObjects();
        program=0;
        check();
        return remaining;
    }
}
