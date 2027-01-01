package org.animlab;

/** UI-thread policy. The animation/event clock belongs to the caller and is never rate-divided here. */
public final class PacingPolicy {
    public static final class Decision {
        public final long sampleNs, periodNs, missedCallbackPeriods;
        public final int level;
        public final boolean draw;
        Decision(long sample,long period,long missed,int quality,boolean present) {
            sampleNs=sample;periodNs=period;missedCallbackPeriods=missed;level=quality;draw=present;
        }
    }
    private boolean visible=true;
    private long lastCallback=-1,lastDraw=-1,changed=-1;
    private int late,healthy,level;
    public void visible(boolean value) {
        if(visible==value)return;
        visible=value;lastCallback=lastDraw=-1;late=healthy=0;changed=-1;
    }
    public Decision frame(long vsync,long now,float hz,boolean interactive,int thermal,boolean enabled) {
        if(vsync<0||now<vsync||!(hz>=1 && hz<=1000))throw new IllegalArgumentException("frame timestamp/refresh");
        final long period=Math.round(1_000_000_000d/hz),age=now-vsync,missed=age/period;
        final long corrected=now-(age%period);
        if(!visible)return new Decision(corrected,period,missed,level,false);
        if(lastCallback>=0&&vsync<lastCallback)throw new IllegalArgumentException("non-monotonic vsync");
        if(vsync==lastCallback)return new Decision(corrected,period,missed,level,false);
        lastCallback=vsync;
        if(!enabled){level=0;late=healthy=0;changed=-1;lastDraw=corrected;return new Decision(corrected,period,missed,0,true);}
        if(missed>0){late++;healthy=0;}else{healthy++;late=0;}
        final boolean cooled=changed<0 || now-changed>=500_000_000L;
        final int required=thermal>=4?2:thermal>=3?1:0;
        int next=level;
        if(required>level)next=required;
        else if(cooled && late>=3)next=Math.min(2,level+1);
        else if(cooled && healthy>=30 && level>required)next=level-1;
        if(next!=level){level=next;changed=now;late=healthy=0;}
        // Logical events still run at the original caller's clock; only optional work is decimated.
        final long interval=Math.max(period,Math.round(1_000_000_000d/(interactive?(level==0?60:level==1?30:20):12)));
        final boolean draw=lastDraw<0 || corrected-lastDraw>=interval-period/16;
        if(draw)lastDraw=corrected;
        return new Decision(corrected,period,missed,level,draw);
    }
}
