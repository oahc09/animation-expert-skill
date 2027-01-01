package org.animlab;

/** Sample platform-reported back progress; never infer display timing from callbacks. All distances are pixels. */
final class BackGestureCurve {
    static final class Pose {
        final float x,scale;
        Pose(float x,float scale) { this.x=x;this.scale=scale; }
    }
    private boolean active,ended,closed;
    private float baseX,baseScale=1;
    private int sign=1;
    boolean begin(boolean fromRight,float currentX,float currentScale) {
        if(closed || ended || !Float.isFinite(currentX) || !Float.isFinite(currentScale) || currentScale<=0) return false;
        active=true;sign=fromRight?-1:1;baseX=currentX;baseScale=currentScale;return true;
    }
    Pose sample(float p,int width) {
        if(!active || closed || ended || !Float.isFinite(p) || width<=0) return null;
        p=Math.min(1,Math.max(0,p));
        float e=p*p*(3-2*p);
        return new Pose(baseX+(sign*width*.10f-baseX)*e,baseScale+(.90f-baseScale)*e);
    }
    boolean cancel() { if(closed || ended || !active)return false;active=false;return true; }
    boolean invoke() { if(closed || ended)return false;ended=true;active=false;return true; }
    void close() {closed=true;active=false;}
}
