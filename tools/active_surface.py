"""Geometry actually rasterized in MuJoCo: full-body controls and close-ups of chest-bound tissue."""
import math
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from tools.articulated_body import checked,xml

def render(shots,out):
    mj=checked()
    from OpenGL import GL
    out=Path(out);out.parent.mkdir(parents=True,exist_ok=True)
    w,h=320,220;sheet=Image.new('RGB',(w*3,(h+25)*2),'#122421');draw=ImageDraw.Draw(sheet);rows=[]
    for row,(tag,s) in enumerate((('A',.87),('B',1.13))):
        m=mj.MjModel.from_xml_string(xml(s,tag));d=mj.MjData(m)
        with mj.Renderer(m,height=h,width=w) as renderer:
            device=GL.glGetString(GL.GL_RENDERER).decode()
            for col,(mode,time,label) in enumerate(((-1,719,'controlled (+0.20 m/s)'),(1,719,'inverted feedback'),(-1,244,'chest patch: actual / rigid'))):
                _,_,_,_,_,q,pts,ref=next(v for v in shots if v[0]==tag and v[2]==mode and v[4]==time)
                d.qpos[:]=q;mj.mj_forward(m,d)
                cam=mj.MjvCamera();mj.mjv_defaultCamera(cam);cam.azimuth=-115 if col==2 else 55;cam.elevation=-9
                cloud=np.concatenate((d.geom_xpos[1:]-m.geom_rbound[1:,None],d.geom_xpos[1:]+m.geom_rbound[1:,None]))
                center=(cloud.max(0)+cloud.min(0))/2;radius=np.max(np.linalg.norm(cloud-center,axis=1))
                cam.lookat[:]=center if col<2 else pts.mean(0);cam.distance=(radius*1.13/math.sin(math.radians(m.vis.global_.fovy)/2)) if col<2 else .31*s
                renderer.update_scene(d,camera=cam);base=renderer.render().copy()
                if col==2:
                    scene=renderer.scene
                    for a,b,color,r in [(pts[i],pts[3],[1,.42,.05,1],.0023*s) for i in (0,1,2)]+[(pts[i],pts[(i+1)%3],[.24,.88,1,1],.0017*s) for i in (0,1,2)]+[(ref[3],ref[3]+np.array([0,0,.006*s]),[.78,.26,1,1],.0019*s)]:
                        g=scene.geoms[scene.ngeom];mj.mjv_initGeom(g,mj.mjtGeom.mjGEOM_CAPSULE,np.ones(3),np.zeros(3),np.eye(3).ravel(),np.array(color,dtype=np.float32));mj.mjv_connector(g,mj.mjtGeom.mjGEOM_CAPSULE,r,a,b);scene.ngeom+=1
                pic=renderer.render().copy();changed=int(np.count_nonzero(np.any(base!=pic,axis=2)))
                if col==2:assert changed>10,(tag,changed)
                else:
                    renderer.enable_segmentation_rendering();renderer.update_scene(d,camera=cam);seg=renderer.render();renderer.disable_segmentation_rendering();y,x=np.where((seg[:,:,1]==mj.mjtObj.mjOBJ_GEOM)&(seg[:,:,0]>0));assert len(x)>100 and min(x.min(),y.min(),w-1-x.max(),h-1-y.max())>=3
                sheet.paste(Image.fromarray(pic),(col*w,row*(h+25)+25));draw.text((col*w+6,row*(h+25)+5),tag+' / '+label,fill='#dce9d7')
                rows.append(dict(build=tag,label=label,step=time,actualRasterChangePixels=changed))
    sheet.save(out,'WEBP',lossless=True)
    return dict(renderer=device,frames=rows,closeup='orange connects actual deformed tip, violet marks rigid tip; cyan = pinned triangle')
