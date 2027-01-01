package org.animlab;

import android.content.res.AssetManager;
import android.graphics.Bitmap;
import android.opengl.GLUtils;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.FloatBuffer;
import java.nio.ShortBuffer;
import static android.opengl.GLES30.*;

final class SceneGPU {
    private static final String VERT="""
        #version 300 es
        layout(location=0) in vec2 p;
        layout(location=1) in vec2 local;
        layout(location=2) in vec4 rgba;
        out vec2 uv;
        out vec4 tint;
        void main(){
            uv=local;
            tint=rgba;
            gl_Position=vec4(p.x/384.-1.,1.-p.y/480.,0.,1.);
        }
        """;
    private static final String FRAG="""
        #version 300 es
        precision highp float;
        in vec2 uv;
        in vec4 tint;
        uniform sampler2D sky;
        uniform sampler2D stars;
        uniform vec2 scale;
        out vec4 color;
        void main(){
            if(tint.a<0.) color=texture(sky,uv);
            else if(tint.a==0.) color=texture(stars,uv);
            else {
                // On the logical pixel grid include the boundary sample nearest
                // the ellipse along its dominant gradient axis.
                vec2 delta=abs(vec2(dFdx(uv.x),dFdy(uv.y)))*scale;
                vec2 edge=delta*(abs(uv)-.5*delta);
                float a=min(tint.a,1.)*step(dot(uv,uv),1.+max(edge.x,edge.y));
                if(tint.a>1.) {
                    vec2 inner=1.-delta*tint.a;
                    a*=step(0.,uv.y)*step(1.,length(uv/inner));
                }
                color=vec4(tint.rgb*a,a);
            }
        }
        """;
    private final int[] textures=new int[2],buffers=new int[2];
    private final int[][] rects=new int[60][6];
    private int atlasHeight;
    private final int flat,gem,scale;
    private final boolean mixed;
    private final FloatBuffer batch=direct(256*6*8*4).asFloatBuffer();
    private static ByteBuffer direct(int bytes) {
        return ByteBuffer.allocateDirect(bytes).order(ByteOrder.nativeOrder());
    }
    static int link(String vertex,String fragment,String... feedback) {
        int v=SkinGPU.compile(GL_VERTEX_SHADER,vertex),f=SkinGPU.compile(GL_FRAGMENT_SHADER,fragment);
        int program=glCreateProgram();
        glAttachShader(program,v);glAttachShader(program,f);
        if(feedback.length>0) glTransformFeedbackVaryings(program,feedback,GL_INTERLEAVED_ATTRIBS);
        glLinkProgram(program);
        glDeleteShader(v);glDeleteShader(f);
        int[] status=new int[1];
        glGetProgramiv(program,GL_LINK_STATUS,status,0);
        if(status[0]==0) throw new IllegalStateException(glGetProgramInfoLog(program));
        return program;
    }
    private final ResourceProbe probe;
    SceneGPU(AssetManager assets,boolean mixed,boolean crystal,ResourceProbe probe) {
        this.probe=probe;
        this.mixed=mixed;
        flat=link(VERT,FRAG);
        scale=glGetUniformLocation(flat,"scale");
        glUseProgram(flat);
        glUniform1i(glGetUniformLocation(flat,"sky"),0);
        glUniform1i(glGetUniformLocation(flat,"stars"),mixed?1:0);
        glGenTextures(mixed?2:1,textures,0);
        glGenBuffers(2,buffers,0);
        try {
            for(int i=0;i<(mixed?2:1);i++) {
                Bitmap bitmap=AssetFailure.decode(assets,i==0?"sky.png":"stars.png",false);
                try {
                    atlasHeight=bitmap.getHeight();
                    glActiveTexture(GL_TEXTURE0+i);
                    glBindTexture(GL_TEXTURE_2D,textures[i]);
                    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_LINEAR);
                    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_LINEAR);
                    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_S,GL_CLAMP_TO_EDGE);
                    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_T,GL_CLAMP_TO_EDGE);
                    GLUtils.texImage2D(GL_TEXTURE_2D,0,bitmap,0);
                    if(probe!=null) probe.texture(i,bitmap,0);
                } finally {bitmap.recycle();}
            }
            if(mixed) try(BufferedReader reader=new BufferedReader(new InputStreamReader(assets.open("stars.txt")))) {
                for(int[] rect:rects) {
                    String line=reader.readLine();
                    if(line==null) throw new IOException("incomplete atlas");
                    String[] row=line.split(" ");
                    if(row.length!=6) throw new IOException("invalid atlas row");
                    for(int j=0;j<6;j++) rect[j]=Integer.parseInt(row[j]);
                }
            }
        } catch(IOException|NumberFormatException|AssetFailure ex) {
            glUseProgram(0);
            glDeleteTextures(2,textures,0);
            glDeleteBuffers(2,buffers,0);
            glDeleteProgram(flat);
            if(ex instanceof AssetFailure) throw (AssetFailure)ex;
            throw new AssetFailure("stars.txt",ex);
        }
        gem=crystal?link(GEM_VERT,GEM_FRAG):0;
        if(crystal) prepareGem();
        glEnable(GL_BLEND);
        glBlendFunc(GL_ONE,GL_ONE_MINUS_SRC_ALPHA);
        glClearColor(.047f,.096f,.17f,1);
    }
    void release() {
        glUseProgram(0);
        glDeleteTextures(2,textures,0);
        glDeleteBuffers(2,buffers,0);
        glDeleteProgram(flat);
        if(gem!=0) glDeleteProgram(gem);
        if(probe!=null) {
            probe.check(flat,textures,buffers);
            probe.check(gem,null,null);
        }
    }
    private static final int[] ORDER={0,1,2,2,1,3};
    private void quad(double x,double y,double w,double h,double u,double v,double du,double dv,int rgb,float a) {
        for(int j:ORDER) {
            int i=j&1,k=j>>1;
            batch.put((float)(x+w*i)).put((float)(y+h*k)).put((float)(u+du*i)).put((float)(v+dv*k));
            batch.put((rgb>>16)/255f).put(((rgb>>8)&255)/255f).put((rgb&255)/255f).put(a);
        }
    }
    private static final double K=768*.393,GROUND=960*.859;
    private float[] pose;
    private double x(int i){return 768*.485+K*pose[2*i];}
    private double y(int i){return GROUND-K*(pose[2*i+1]+.60);}
    private void spot(double x,double y,double rx,double ry,int color) {
        ellipse(x,y,rx,ry,color,1);
    }
    private void ellipse(double x,double y,double rx,double ry,int color,float alpha) {
        int left=(int)(x-K*rx),top=(int)(y-K*ry);
        double w=((int)(x+K*rx)-left)*.5+1,h=((int)(y+K*ry)-top)*.5+1;
        double u=w/(w-1),v=h/(h-1);
        quad(left-.5,top-.5,2*w,2*h,-u,-v,2*u,2*v,color,alpha);
    }
    private void capsule(double ax,double ay,double bx,double by,double r,int color) {
        double dx=(int)bx-(int)ax,dy=(int)by-(int)ay,len=Math.hypot(dx,dy);
        if(len>0) for(int j:ORDER) {
            int i=j&1;
            double q=((j>>1)*2-1)*((int)(2*K*r)*.5)/len;
            batch.put((float)((int)ax+.5+i*dx-q*dy)).put((float)((int)ay+.5+i*dy+q*dx)).put(0).put(0);
            batch.put((color>>16)/255f).put(((color>>8)&255)/255f).put((color&255)/255f).put(1);
        }
        spot(ax,ay,r,r,color);spot(bx,by,r,r,color);
    }
    private void sheep() {
        int ink=0x302a39,cream=0xfff2cf,wool=0xfff8e3,shadow=0xd9caa6;
        double x=x(0),y=y(0);
        quad(x-.48*K,GROUND-.064*K,.96*K,.128*K,-1,-1,2,2,0x05202e,.39f);
        for(int s=0;s<2;s++) {
            capsule(x(6+s),y(6+s)-.09*K,x(15+s),y(15+s),.07,0x594353);
            spot(x(15+s),y(15+s),.086,.061,ink);
        }
        spot(x(18),y(18),.115,.117,cream);
        for(int i=0;i<11;i++) {
            double t=i*Math.PI*2/11,a=x+.34*K*Math.cos(t),b=y+.11*K+.23*K*Math.sin(t);
            spot(a,b+.033*K,.132,.135,shadow);spot(a,b,.132,.135,cream);
        }
        spot(x,y+.08*K,.401,.294,cream);spot(x-.045*K,y+.12*K,.332,.204,wool);
        int scarf=pose[42]==0?0xef6549:0x1eac98,dark=pose[42]==0?0xb53636:0x097871;
        capsule(x(19),y(19),x(19)+(.20+pose[40]*.22)*K,y(19)+(.20-.22*Math.abs(pose[40]))*K,.062,dark);
        spot(x,y+.015*K,.363,.114,dark);spot(x,y-.014*K,.377,.10,scarf);spot(x(19),y(19),.087,.076,scarf);
        for(int i=2;i<=3;i++) {
            capsule(x(i),y(i),x(i+2),y(i+2),.112,ink);
            capsule(.6*x(i)+.4*x(i+2),.6*y(i)+.4*y(i+2),x(i+2),y(i+2),.063,0xe69483);
        }
        spot(x(1),y(1),.427,.359,cream);spot(x(1),y(1)+.048*K,.345,.285,ink);
        for(int i=10;i<15;i++) {
            spot(x(i),y(i)+.022*K,.139,.135,shadow);spot(x(i),y(i),.141,.135,wool);
        }
        for(int s=-1;s<=1;s+=2) {
            double a=x(9)+s*.145*K,b=y(9);
            spot(x(9)+s*.226*K,b+.09*K,.049,.021,0xbb7075);
            if(pose[41]!=0) ellipse(a,b-.0075*K,.041,.0325,wool,6);
            else {
                spot(a,b,.034,.046,wool);spot(a+.004*K,b+.006*K,.021,.028,0x181828);
                spot(a-.003*K,b-.01*K,.008,.009,0xffffff);
            }
            ellipse(x(17)+s*.037*K,y(17)+.019*K,.037,.034,0xf7c5a9,4);
        }
        spot(x(17),y(17),.037,.023,0xf7c5a9);
        particles=0;
        if(Math.abs(pose[40])>.05) for(int i=44;i<68;i+=level==2?4:2) {
            particles++;
            double a=768*pose[i],b=960*(.18+.5*pose[i+1]);
            spot(a,b,.02,.005,0xf7e89f);spot(a,b,.005,.02,0xf7e89f);
        }
    }

    // 100 rings of 100 vertices. Duplicate the equator to keep the facet boundary sharp.
    private static final String GEM_VERT="""
        #version 300 es
        precision highp float;
        uniform mat3 bones[64];
        uniform vec2 center;
        out vec3 world;
        out float upper;
        flat out vec4 bounds;
        out vec2 pixel;
        vec3 corner(float n) {
            float a=n*1.047197551;
            return vec3(.74*cos(a),0.,.74*sin(a));
        }
        vec2 expandCorner(vec2 a,vec2 b,vec2 c) {
            vec2 u=b-a,v=c-a;
            float det=u.x*v.y-u.y*v.x;
            if(abs(det)<.01) return a;
            vec2 offset=-.5*(u*max(abs(v.x),abs(v.y))+v*max(abs(u.x),abs(u.y)))/abs(det);
            return a+clamp(offset,vec2(-48.),vec2(48.));
        }
        void main(){
            int row=gl_VertexID/100,col=gl_VertexID%100;
            int side=col*6/100;
            int start=(side*100+5)/6,end=((side+1)*100+5)/6-1;
            float t=float(col-start)/float(end-start);
            vec3 a=corner(float(side)),b=corner(float(side+1));
            vec3 ring=mix(a,b,t);
            upper=step(50.,float(row));
            float phase=float(row%50)/49.;
            vec3 tip=vec3(0.,mix(-1.21,1.15,upper),0.);
            vec3 p=mix(ring,tip,phase);
            float id=(.5+(upper-.5)*phase)*63.;
            int j=min(62,int(id));
            world=mix(bones[j]*p,bones[j+1]*p,id-float(j));
            // Duplicate facet seams. Expand only projected coverage and keep the
            // skinned surface for lighting and plane-corrected depth.
            vec3 A=.5*(bones[31]*a+bones[32]*a),B=.5*(bones[31]*b+bones[32]*b);
            vec3 C=bones[row<50?0:63]*tip;
            vec2 k=vec2(72.192,-72.192);
            vec2 x=roundEven(center+A.xy*k),y=roundEven(center+B.xy*k),z=roundEven(center+C.xy*k);
            vec2 xy=mix(expandCorner(x,y,z),expandCorner(y,z,x),t);
            vec2 projected=mix(xy,expandCorner(z,x,y),phase);
            vec2 shift=(projected-center)/k-mix(mix(A,B,t),C,phase).xy;
            vec3 n=normalize(cross(B-A,C-A));
            // Nearly edge-on planes cannot be expanded without large depth errors.
            float depth=world.z;
            if(abs(n.z)>.01) depth-=dot(n.xy,shift)/n.z;
            else shift=vec2(0.);
            vec2 pos=center+(world.xy+shift)*k+.5;
            bounds=vec4(min(min(x,y),z),max(max(x,y),z)+1.);
            pixel=pos;
            gl_Position=vec4(pos.x/384.-1.,1.-pos.y/480.,-depth*.5,1.);
        }
        """;
    private static final String GEM_FRAG="""
        #version 300 es
        precision highp float;
        in vec3 world;
        in float upper;
        flat in vec4 bounds;
        in vec2 pixel;
        out vec4 color;
        void main(){
            vec3 n=normalize(cross(dFdx(world),dFdy(world)));
            if(any(lessThan(pixel,bounds.xy)) || any(greaterThanEqual(pixel,bounds.zw))) discard;
            if(n.z<0.) n=-n;
            float lum=.66+.47*max(0.,dot(n,vec3(-.45,.72,.51)));
            color=vec4(lum*mix(vec3(54,157,217),vec3(130,255,242),upper)/255.,1.);
        }
        """;
    private final float[] matrices=new float[64*9];
    private int center,bones,indices;
    private double gemX,gemY,gemYaw;
    private float screenX,screenY;
    void describe(org.json.JSONObject row) throws org.json.JSONException {
        org.json.JSONObject points=new org.json.JSONObject();
        String[] names={"tipL","tipR","footL","footR","nose"};
        int[] ids={4,5,6,7,17};
        for(int i=0;i<ids.length;i++)
            points.put(names[i],new org.json.JSONArray().put(x(ids[i])).put(y(ids[i])));
        row.put("keypoints",points);
        row.put("frame",(int)pose[mixed?43:41]);
        if(mixed) row.put("cometRect",new org.json.JSONArray(rects[visualFrame]))
            .put("visualFrame",visualFrame).put("particlesDrawn",particles).put("budgetLevel",level);
        if(gem!=0) {
            points.put("crystal",new org.json.JSONArray().put(screenX).put(screenY));
            double s=Math.sin(gemYaw/2),c=Math.cos(gemYaw/2),a=Math.sin(.1),b=Math.cos(.1);
            row.getJSONObject("joints").put("crystal",new org.json.JSONObject()
                .put("p",new org.json.JSONArray().put(gemX).put(gemY).put(0))
                .put("q",new org.json.JSONArray().put(s*a).put(s*b).put(c*a).put(c*b)));
        }
    }
    private void prepareGem() {
        center=glGetUniformLocation(gem,"center");
        bones=glGetUniformLocation(gem,"bones[0]");
        ShortBuffer faces=direct(98*99*6*2).asShortBuffer();
        for(int y=0;y<99;y++) if(y!=49) for(int x=0;x<99;x++) {
            if(x*6/100!=(x+1)*6/100) continue;
            int a=y*100+x;
            faces.put((short)a).put((short)(a+1)).put((short)(a+100));
            faces.put((short)(a+1)).put((short)(a+101)).put((short)(a+100));
        }
        indices=faces.position();
        faces.flip();
        glBindBuffer(GL_ELEMENT_ARRAY_BUFFER,buffers[1]);
        glBufferData(GL_ELEMENT_ARRAY_BUFFER,indices*2,faces,GL_STATIC_DRAW);
        if(probe!=null) probe.buffer(GL_ELEMENT_ARRAY_BUFFER,true);
    }
    long uploadNs,paletteNs;
    int uploadBytes;
    private long previousUs=-1;
    private void crystal(long us,boolean measure) {
        glEnable(GL_DEPTH_TEST);
        glUseProgram(gem);
        gemX=.82+.06*Math.sin(us/4e5);
        gemY=.64+.08*Math.sin(us/3e5);
        gemYaw=us/6e5;
        screenX=(float)(768*(.49+.45*gemX));
        screenY=(float)(960*(.56-.48*gemY));
        glUniform2f(center,screenX,screenY);
        long start=measure?System.nanoTime():0;
        double a=Math.cos(.19),b=Math.sin(.19),c=Math.cos(.2),d=Math.sin(.2);
        for(int i=0;i<64;i++) {
            // Sub-pixel torsion along the gem's vertical axis, then camera X, yaw Y and roll Z.
            // Anchor the two tips and equator so grid rounding is stable across facets.
            double yaw=gemYaw+.0003*Math.sin(us/3e5+i*.1)*Math.sin(i*Math.PI*2/63.);
            double e=Math.cos(yaw),f=Math.sin(yaw);
            int j=i*9;
            matrices[j]=(float)(e*c); matrices[j+1]=(float)(a*d+b*f*c); matrices[j+2]=(float)(b*d-a*f*c);
            matrices[j+3]=(float)(-e*d); matrices[j+4]=(float)(a*c-b*f*d); matrices[j+5]=(float)(b*c+a*f*d);
            matrices[j+6]=(float)f; matrices[j+7]=(float)(-b*e); matrices[j+8]=(float)(a*e);
        }
        long packed=measure?System.nanoTime():0;
        glUniformMatrix3fv(bones,64,false,matrices,0);
        if(probe!=null) probe.upload(matrices.length*4);
        if(measure) {
            uploadNs+=System.nanoTime()-packed;
            uploadBytes+=matrices.length*4;
            paletteNs=packed-start;
        }
        glDrawElements(GL_TRIANGLES,indices,GL_UNSIGNED_SHORT,0);
        glDisable(GL_DEPTH_TEST);
    }
    private int level,visualFrame,particles;
    private void prepareBatch(float[] packet) {
        pose=packet;
        batch.clear();
        quad(0,0,768,960,0,0,1,1,0,-1);
        if(mixed) {
            visualFrame=(int)packet[43];
            if(level>0) visualFrame-=visualFrame%2;
            int[] r=rects[visualFrame];
            quad(r[0],r[1],r[2],r[3],r[4]/2048.,r[5]/(double)atlasHeight,
                    r[2]/2048.,r[3]/(double)atlasHeight,0,0);
        }
        sheep();
        batch.flip();
    }
    void draw(float[] packet,long us,int w,int h,boolean measure,boolean reuse,int qualityLevel) {
        int vw=Math.min(w,h*4/5),vh=vw*5/4;
        glViewport((w-vw)/2,(h-vh)/2,vw,vh);
        glClear(GL_COLOR_BUFFER_BIT|GL_DEPTH_BUFFER_BIT);
        glUseProgram(flat);
        glUniform2f(scale,vw/768f,vh/960f);
        glBindBuffer(GL_ARRAY_BUFFER,buffers[0]);
        uploadNs=paletteNs=0;
        uploadBytes=0;
        if(!reuse || previousUs!=us || level!=qualityLevel) {
            level=qualityLevel;
            prepareBatch(packet);
            uploadBytes=batch.remaining()*4;
            long start=measure?System.nanoTime():0;
            glBufferData(GL_ARRAY_BUFFER,uploadBytes,batch,GL_STREAM_DRAW);
            if(probe!=null) probe.buffer(GL_ARRAY_BUFFER,true);
            if(measure) uploadNs=System.nanoTime()-start;
            previousUs=us;
        }
        for(int i=0;i<3;i++) {
            glEnableVertexAttribArray(i);
            glVertexAttribPointer(i,i==2?4:2,GL_FLOAT,false,32,i*8);
        }
        glDrawArrays(GL_TRIANGLES,0,batch.remaining()/8);
        for(int i=0;i<3;i++) glDisableVertexAttribArray(i);
        if(gem!=0) crystal(us,measure);
        int error=glGetError();
        if(error!=GL_NO_ERROR) throw new IllegalStateException("scene GLES "+error);
    }
}
