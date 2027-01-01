"""A declared world/absolute Spine 4.2 attachment-setup constraint reader (unit skeleton).

This adapter does not claim to run an entire vendor animation graph. Other stages must provide
their evaluated target pose explicitly, or be reported as not evaluated by a caller.
"""
from math import atan2,cos,sin,hypot,radians,remainder,tau
from tools.rig_import import InputError,keys,number,ident,setup,affine,compose
from tools.spine_inheritance import frame

def solve_axis(bone,target,c):
    ax,bx,ay,by,x,y=bone;u,v,w,z,tx,ty=target
    target_hand=1 if u*z-v*w>0 else -1
    norm=lambda a,b:hypot(a,b)
    def direction(xx,yy):return atan2(yy,xx)
    def shortest(a):return remainder(a,tau)
    def unit(angle,r):return (cos(angle)*r,sin(angle)*r)
    mx,my,mr,msx,msy,msh=c['weights'];ox,oy,orr,osx,osy,osh=c['offset']
    if not any(c['weights']):return bone
    x+=mx*(u*ox+v*oy+tx-x);y+=my*(w*ox+z*oy+ty-y)
    if not (mr or msx or msy or msh):return (ax,bx,ay,by,x,y)
    A=direction(ax,ay);B=direction(bx,by);U=direction(u,w);V=direction(v,z)
    giro=mr*shortest(U-A+target_hand*radians(orr));A+=giro;B+=giro
    la=norm(ax,ay);lb=norm(bx,by)
    if la:la+=msx*(norm(u,w)+osx-la)
    if lb:lb+=msy*(norm(v,z)+osy-lb)
    # Offsets may extrapolate a length across zero. Preserve the post-scale axis direction.
    if la<0:A+=tau/2;la=-la
    if lb<0:B+=tau/2;lb=-lb
    B+=msh*(shortest((V-U)-(B-A))+target_hand*radians(osh))
    ax,ay=unit(A,la);bx,by=unit(B,lb)
    return (ax,bx,ay,by,x,y)

def parse(rows,bones):
    names=set(bones);out=[];seen=set()
    for i,d in enumerate(rows):
        p=f'/transform/{i}';keys(d,p,{k:'converted' for k in ('name','order','target','bones','skin','local','relative','rotation','x','y','scaleX','scaleY','shearY','mixRotate','mixX','mixY','mixScaleX','mixScaleY','mixShearY')},[])
        for k in ('skin','local','relative'):
            if k in d and d[k] is not False:raise InputError(p+'/'+k,'outside declared unconditional world/absolute subset')
        name=ident(d,'name',p);target=ident(d,'target',p);order=d.get('order',0);driven=d.get('bones',[])
        if name in seen or type(order)is not int or order<0:raise InputError(p,'duplicate constraint or invalid stage order')
        seen.add(name)
        if target not in names:raise InputError(p+'/target','source bone not found')
        if not isinstance(driven,list) or not driven or any(not isinstance(x,str) or x not in names for x in driven) or len(set(driven))!=len(driven):raise InputError(p+'/bones','expected unique known bone names')
        weights=[number(d,'mixX',1,p),number(d,'mixY',d.get('mixX',1),p),number(d,'mixRotate',1,p),number(d,'mixScaleX',1,p),number(d,'mixScaleY',d.get('mixScaleX',1),p),number(d,'mixShearY',1,p)]
        if not all(0<=w<=1 for w in weights):raise InputError(p,'mix outside [0,1]')
        out.append({'name':name,'order':order,'target':target,'bones':tuple(driven),'weights':weights,'offset':[number(d,k,0,p) for k in ('x','y','rotation','scaleX','scaleY','shearY')]})
    return sorted(out,key=lambda c:c['order'])

def solve(doc,rows):
    ir=setup(doc,'spine42',[]);bones={b['name']:b for b in doc['bones']};steps=parse(rows,bones)
    world=dict(ir['world']);history=[];events=[];last={}
    def parent_chain(name):
        while name in bones:
            yield name;name=bones[name].get('parent')
    def update_child(name):
        b=bones[name];p=world[b['parent']];r=b.get('rotation',0);hx=b.get('shearX',0);hy=b.get('shearY',0);sx=b.get('scaleX',1);sy=b.get('scaleY',1)
        raw=affine(b.get('x',0),b.get('y',0),r+hx,r+hy,sx,sy)
        return frame(p,raw,b.get('inherit','normal'),r,hx,hy,sx,sy)
    for c in steps:
        target=c['target']
        for n in c['bones']:
            if n in parent_chain(target):raise InputError('/transform/'+c['name'],'target depends on driven bone: '+n)
            if n in last:
                other=last[n];events.append({'bone':n,'previousWriter':other['name'],'writer':c['name'],'previousOrder':other['order'],'order':c['order']})
                if other['order']==c['order']:raise InputError('/transform/'+c['name'],'ambiguous writers at same order: '+other['name']+' and '+c['name']+' -> '+n)
            prior=world[n];world[n]=solve_axis(prior,world[target],c);affected=[]
            for child in ir['order']:
                if child!=n and n in parent_chain(child):
                    if child in last:events.append({'bone':child,'previousWriter':last[child]['name'],'writer':c['name'],'reason':'later parent recomputation replaces earlier child write'})
                    world[child]=update_child(child);affected.append(child)
            last[n]=c;history.append(dict(stage=c['order'],constraint=c['name'],bone=n,target=target,before=prior,after=world[n],propagated=affected))
    return world,history,events
