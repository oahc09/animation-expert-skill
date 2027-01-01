package org.animlab;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.FloatBuffer;
import static android.opengl.GLES30.*;

/** Rigid boxes in joint-local coordinates, fifteen bones per variant. */
final class RobotMesh {
    private static final String VERT="""
        #version 300 es
        layout(location=0) in vec3 point;
        layout(location=1) in vec3 normal;
        layout(location=2) in vec3 rgb;
        layout(location=3) in float bone;
        uniform mat4 pose[30];
        uniform vec2 origins;
        out vec3 positioned;
        flat out vec3 paint;
        void main(){
            int j=int(bone);
            mat4 transform=pose[j];
            positioned=(transform*vec4(point,1.)).xyz;
            vec3 n=mat3(transform)*normal;
            if(n.z<0.) n=-n;
            paint=rgb*(.66+.47*max(0.,dot(n,vec3(-.45,.72,.51))));
            vec2 screen=vec2(origins[j/15],628.)+positioned.xy*vec2(268.,-268.);
            // Both ends of each projected face belong to the integer pixel grid.
            int axis=normal.x!=0.?0:normal.y!=0.?1:2;
            int id=gl_VertexID%6;
            float su=(id==1 || id==3 || id==4)?1.:-1.;
            float sv=(id==2 || id>=4)?1.:-1.;
            vec2 u=transform[(axis+1)%3].xy*su;
            vec2 v=transform[(axis+2)%3].xy*sv;
            vec2 outward=sign(u/max(length(u),.001)+v/max(length(v),.001));
            vec2 sampleAt=roundEven(screen)+outward*vec2(.5,-.5);
            vec2 shift=(sampleAt-screen)*vec2(1.,-1.)/268.;
            float z=positioned.z-dot(n.xy,shift)/max(n.z,.01);
            screen=sampleAt+.5;
            gl_Position=vec4(screen.x/600.-1.,1.-screen.y/400.,-z*.25,1.);
            gl_PointSize=1.;
        }
        """;
    private static final String FRAG="""
        #version 300 es
        precision highp float;
        flat in vec3 paint;
        out vec4 pixel;
        void main(){ pixel=vec4(paint,1.); }
        """;
    private static final int STRIDE=10;
    private static final int[] TRI={0,1,2,1,3,2};
    private final FloatBuffer vertices=ByteBuffer.allocateDirect(2*21*36*STRIDE*4)
        .order(ByteOrder.nativeOrder()).asFloatBuffer();
    private final int[] buffers=new int[2];
    private final int program,count,pose,origins;

    private void box(int bone,float x,float y,float z,float w,float h,float d,int rgb) {
        float[] center={x,y,z},size={w,h,d};
        for(int axis=0;axis<3;axis++) for(int side=-1;side<=1;side+=2) for(int v:TRI) {
            for(int j=0;j<3;j++) {
                int sign=j==axis?side:j==(axis+1)%3?(v&1)*2-1:(v>>1)*2-1;
                vertices.put(center[j]+sign*size[j]*.5f);
            }
            for(int j=0;j<3;j++) vertices.put(j==axis?side:0);
            vertices.put((rgb>>16)/255f).put(((rgb>>8)&255)/255f).put((rgb&255)/255f).put(bone);
        }
    }
    private final ResourceProbe probe;
    RobotMesh(ResourceProbe probe) {
        this.probe=probe;
        for(int i=0;i<2;i++) {
            int base=i*15,accent=i==0?0xff9951:0x49d8cb,dark=0x253649,light=0xeaf2f0;
            box(base,0,0,0,.42f,.18f,.25f,dark);
            box(base+1,0,0,0,.44f,.4f,.28f,light);
            box(base+1,0,.03f,.148f,.30f,.12f,.02f,accent);
            box(base+2,0,.064f,0,.42f,.34f,.37f,accent);
            box(base+2,0,.069f,.185f,.35f,.17f,.045f,dark);
            for(int s=0;s<2;s++) {
                int hip=base+3+s*6;
                float len=i==0?.5f:.6f;
                box(base+2,.086f*(s*2-1),.07f,.217f,.037f,.07f,.02f,0xc5ffff);
                box(hip,0,-len/2,0,.179f,len,.18f,dark);
                box(hip+1,0,-len/2,0,.179f,len,.18f,light);
                box(hip+1,0,0,0,.156f,.14f,.156f,dark);
                box(hip+2,0,0,.055f,.19f,.122f,.321f,accent);
                box(hip+3,0,-.135f,0,.14f,.27f,.18f,accent);
                box(hip+4,0,-.11f,0,.128f,.235f,.14f,light);
                box(hip+5,0,0,0,.15f,.13f,.15f,dark);
            }
        }
        vertices.flip();
        count=vertices.remaining()/STRIDE;
        program=SceneGPU.link(VERT,FRAG,"positioned");
        pose=glGetUniformLocation(program,"pose[0]");
        origins=glGetUniformLocation(program,"origins");
        glGenBuffers(2,buffers,0);
        glBindBuffer(GL_ARRAY_BUFFER,buffers[0]);
        glBufferData(GL_ARRAY_BUFFER,vertices.remaining()*4,vertices,GL_STATIC_DRAW);
        glBindBuffer(GL_TRANSFORM_FEEDBACK_BUFFER,buffers[1]);
        glBufferData(GL_TRANSFORM_FEEDBACK_BUFFER,count*12,null,GL_STREAM_READ);
        if(probe!=null) {
            probe.buffer(GL_ARRAY_BUFFER,true);
            probe.buffer(GL_TRANSFORM_FEEDBACK_BUFFER,false);
        }
    }
    private double error(float[] palette) {
        glBindBufferBase(GL_TRANSFORM_FEEDBACK_BUFFER,0,buffers[1]);
        glEnable(GL_RASTERIZER_DISCARD);
        glBeginTransformFeedback(GL_POINTS);
        glDrawArrays(GL_POINTS,0,count);
        glEndTransformFeedback();
        glDisable(GL_RASTERIZER_DISCARD);
        ByteBuffer bytes=(ByteBuffer)glMapBufferRange(GL_TRANSFORM_FEEDBACK_BUFFER,0,count*12,GL_MAP_READ_BIT);
        if(bytes==null) throw new IllegalStateException("missing biped feedback");
        FloatBuffer points=bytes.order(ByteOrder.nativeOrder()).asFloatBuffer();
        double worst=0;
        for(int i=0;i<count;i++) {
            int v=i*STRIDE,j=16*(int)vertices.get(v+9);
            double distance=0;
            for(int axis=0;axis<3;axis++) {
                double cpu=palette[j+axis+12];
                for(int k=0;k<3;k++) cpu+=(double)palette[j+axis+4*k]*vertices.get(v+k);
                double delta=cpu-points.get();
                distance+=delta*delta;
            }
            worst=Math.max(worst,Math.sqrt(distance));
        }
        if(!glUnmapBuffer(GL_TRANSFORM_FEEDBACK_BUFFER) || !(worst<=1e-4))
            throw new IllegalStateException("biped vertex mismatch "+worst);
        glBindBufferBase(GL_TRANSFORM_FEEDBACK_BUFFER,0,0);
        return worst;
    }
    double draw(float[] palette,int a,int b,boolean feedback) {
        glUseProgram(program);
        glUniformMatrix4fv(pose,30,false,palette,0);
        if(probe!=null) probe.upload(30*16*4);
        glUniform2f(origins,a,b);
        glBindBuffer(GL_ARRAY_BUFFER,buffers[0]);
        for(int i=0;i<4;i++) {
            glEnableVertexAttribArray(i);
            glVertexAttribPointer(i,i==3?1:3,GL_FLOAT,false,STRIDE*4,i*12);
        }
        double worst=feedback?error(palette):0;
        glEnable(GL_DEPTH_TEST);
        glDrawArrays(GL_TRIANGLES,0,count);
        glDisable(GL_DEPTH_TEST);
        for(int i=0;i<4;i++) glDisableVertexAttribArray(i);
        return worst;
    }
    void release() {
        glDeleteBuffers(2,buffers,0);
        glDeleteProgram(program);
        if(probe!=null) probe.check(program,null,buffers);
    }
}
