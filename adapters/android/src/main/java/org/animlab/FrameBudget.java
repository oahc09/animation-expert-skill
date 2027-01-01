package org.animlab;

import android.util.Log;

/** GL-thread controller for the 60 Hz playback target. Never changes the logical clock. */
final class FrameBudget {
    private static final long TARGET=16670000L;
    private long last,total;
    private int count,healthy,level;

    void resetInterval() {
        last=total=0;
        count=healthy=0;
    }

    int frame(long vsync,long tick) {
        long elapsed=vsync-last;
        if(last!=0 && elapsed>0) sample(elapsed,tick);
        last=vsync;
        return level;
    }

    int sample(long elapsed,long tick) {
        total+=elapsed;
        if(++count==6) {
            int before=level;
            if(total>TARGET*count) {
                healthy=0;
                level=Math.min(2,level+1);
            } else if(level>0 && ++healthy==2) {
                level--;
                healthy=0;
            }
            if(before!=level) Log.i("AnimScene","budget tick="+tick+" from="+before+" to="+level+
                " meanNs="+total/count+" reason="+(level>before?"over6":"within12"));
            count=0;
            total=0;
        }
        return level;
    }
}
