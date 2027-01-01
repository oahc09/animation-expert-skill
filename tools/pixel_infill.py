"""Independent bidirectional image interpolator. Produces pixels and confidence, never a skeleton."""
import cv2
import numpy as np

def predict(a,b,t=.5,cut=False):
    if a.shape!=b.shape or a.ndim!=3 or a.shape[2]!=3 or a.dtype!=np.uint8 or b.dtype!=np.uint8 or not np.isfinite(t) or not 0<=t<=1:
        raise ValueError('expected two equally sized RGB8 frames and a fractional time')
    if t in (0,1):return (a if t==0 else b).copy(),np.ones(a.shape[:2],dtype=np.float32),{'method':'locked-endpoint'}
    if cut:return (a if t<.5 else b).copy(),np.zeros(a.shape[:2],dtype=np.float32),{'method':'hard-cut-hold'}
    h,w=a.shape[:2];yy,xx=np.mgrid[:h,:w];grid=np.dstack((xx,yy)).astype('float32')
    def calc(l,r):
        dis=cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
        return dis.calc(cv2.cvtColor(l,cv2.COLOR_RGB2GRAY),cv2.cvtColor(r,cv2.COLOR_RGB2GRAY),None)
    A=calc(a,b);B=calc(b,a)
    def at(image,xy):return cv2.remap(image,xy,None,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
    def locate(im,flow,rev,delta):
        src=grid.copy()
        for _ in range(5):src=grid-delta*at(flow,src)
        move=at(flow,src);dst=src+move
        fb=np.linalg.norm(move+at(rev,dst),axis=-1)
        scale=.8+.06*np.linalg.norm(move,axis=-1)
        matching=np.linalg.norm(src+delta*move-grid,axis=-1)
        inside=(src[:,:,0]>=0)&(src[:,:,0]<=w-1)&(src[:,:,1]>=0)&(src[:,:,1]<=h-1)&(dst[:,:,0]>=0)&(dst[:,:,0]<=w-1)&(dst[:,:,1]>=0)&(dst[:,:,1]<=h-1)
        conf=np.exp(-.5*np.minimum(50,(fb/scale)**2+matching**2))*inside
        return at(im,src).astype(float),conf
    l,c1=locate(a,A,B,t);r,c2=locate(b,B,A,1-t)
    x=(1-t)*c1;y=t*c2;s=x+y
    alpha=np.divide(x,s,out=np.full_like(s,1-t),where=s>1e-6)
    pred=np.round(l*alpha[:,:,None]+r*(1-alpha[:,:,None])).clip(0,255).astype('uint8')
    return pred,np.maximum(c1,c2).astype(np.float32),{'method':'bidirectional-dis-and-consistency','lowConfidenceFraction':float((np.maximum(c1,c2)<.25).mean())}
