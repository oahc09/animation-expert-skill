package org.animlab;

public final class BackGestureCheck {
    static void check(boolean ok,String op){if(!ok)throw new AssertionError(op);}
    static void close(float a,float b){check(Math.abs(a-b)<.0001f,"different "+a+" vs "+b);}
    public static void main(String[] args){
        for(int side=0;side<2;side++){
            int sign=side==0?1:-1;BackGestureCurve g=new BackGestureCurve();
            check(g.sample(.5f,200)==null,"progress before start");check(!g.cancel(),"early cancel");
            check(g.begin(side!=0,0,1),"start");close(g.sample(0,200).x,0);close(g.sample(1,200).x,sign*20);close(g.sample(1,200).scale,.9f);
            close(g.sample(.5f,200).x,sign*10);close(g.sample(.25f,200).x,sign*3.125f); // user reverses without a new gesture
            check(g.sample(Float.NaN,200)==null && g.sample(.8f,0)==null,"invalid geometry");
            check(g.cancel() && !g.cancel() && g.sample(.9f,200)==null,"cancel once");
            check(g.begin(side==0,sign*7,.97f),"interrupt settle");close(g.sample(0,200).scale,.97f);close(g.sample(0,200).x,sign*7);
            check(g.invoke() && !g.invoke() && !g.begin(false,0,1) && !g.cancel(),"invoke exactly once");
        }
        BackGestureCurve hardware=new BackGestureCurve();check(hardware.invoke(),"button without drag");
        BackGestureCurve paused=new BackGestureCurve();paused.begin(false,0,1);paused.close();check(paused.sample(.5f,200)==null && !paused.invoke(),"late callback after pause");
        System.out.println("left/right, reverse, cancel, interruption, commit-only and pause/stale callbacks verified");
    }
}
