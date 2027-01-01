package org.animlab;
import java.nio.file.Files;
import java.nio.file.Path;
public final class PacingCheck {
    static void check(boolean x,String s){if(!x)throw new AssertionError(s);}
    public static void main(String[] args)throws Exception {
        PacingPolicy p=new PacingPolicy();long at=0,logicalEvents=0;int renders=0,held=0,duplicates=0,hotLevel=-1,recovered=-1;
        StringBuilder csv=new StringBuilder("frame,vsync_ns,callback_ns,hz,visible,interactive,thermal,corrected_ns,late_callback_periods,level,render_requested\n");
        long lastEvent=-1,lastNow=-1;
        for(int i=0;i<1000;++i){
            float hz=i<240?60:i<425?120:i<680?90:144;long period=Math.round(1e9/hz);at+=period;
            boolean visible=i<360||i>=420, interact=i<235||i>=550;int thermal=i>=560&&i<650?4:0;
            p.visible(visible);long now=Math.max(lastNow+1000,at+((i%39<3&&i>10)?2*period+period/4:period/8));lastNow=now;
            PacingPolicy.Decision d=p.frame(at,now,hz,interact,thermal,true);
            check(d.sampleNs==at+d.missedCallbackPeriods*period,"corrected lattice");
            check(d.missedCallbackPeriods==(now-at)/period,"independent delay count");
            if(!visible){check(!d.draw,"hidden optional work");held++;}if(d.draw)renders++;
            if(i==561)hotLevel=d.level;if(i==990)recovered=d.level;
            if(visible){long event=at/100_000_000L;
                while(lastEvent<event){++lastEvent;++logicalEvents;}
                PacingPolicy.Decision again=p.frame(at,now,hz,interact,thermal,true);if(again.draw)duplicates++;}
            csv.append(i+","+at+","+now+","+(int)hz+","+visible+","+interact+","+thermal+","+d.sampleNs+","+d.missedCallbackPeriods+","+d.level+","+d.draw+"\n");
        }
        check(hotLevel==2 && recovered<hotLevel,"thermal/recovery");check(held==60&&duplicates==0&&renders>80&&renders<800,"presentation requests");
        check(logicalEvents==lastEvent+1,"event replay");
        PacingPolicy baseline=new PacingPolicy();
        for(int i=0;i<65;i++)check(baseline.frame(i*10000000L,i*10000000L+30000000L,100,true,5,false).draw,"forced off");
        if(args.length>0)Files.writeString(Path.of(args[0]),csv);
        System.out.printf("1000 synthetic vsyncs; optional draws %d, invisible callbacks %d, repeated draws %d; hot level %d, recovered %d. No physical presentation or power measurement.%n",renders,held,duplicates,hotLevel,recovered);
    }
}
