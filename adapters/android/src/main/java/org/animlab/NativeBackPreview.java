package org.animlab;

import android.app.Activity;
import android.os.Build;
import android.util.Log;
import android.view.View;
import android.window.BackEvent;
import android.window.OnBackAnimationCallback;
import android.window.OnBackInvokedCallback;
import android.window.OnBackInvokedDispatcher;

/** Own a single Activity dispatcher callback while resumed. API-specific references stay in nested classes. */
final class NativeBackPreview {
    interface Registration { void remove(); }
    static Registration attach(Activity activity,View target,boolean preview) {
        if(Build.VERSION.SDK_INT>=34 && preview)return Preview34.attach(activity,target);
        if(Build.VERSION.SDK_INT>=33)return Commit33.attach(activity);
        return ()->{};
    }
    private static final class Commit33 {
        static Registration attach(Activity a) {
            OnBackInvokedDispatcher d=a.getOnBackInvokedDispatcher();OnBackInvokedCallback cb=a::finish;
            d.registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT,cb);
            return ()->d.unregisterOnBackInvokedCallback(cb);
        }
    }
    private static final class Preview34 {
        static Registration attach(Activity a,View v) {
            OnBackInvokedDispatcher d=a.getOnBackInvokedDispatcher();BackGestureCurve curve=new BackGestureCurve();
            OnBackAnimationCallback cb=new OnBackAnimationCallback() {
                @Override public void onBackStarted(BackEvent event) {
                    v.animate().cancel();
                    if(curve.begin(event.getSwipeEdge()==BackEvent.EDGE_RIGHT,v.getTranslationX(),v.getScaleX()))
                        Log.i("AnimBack","start edge="+event.getSwipeEdge()+" scope=callback");
                }
                @Override public void onBackProgressed(BackEvent event) {
                    BackGestureCurve.Pose p=curve.sample(event.getProgress(),v.getWidth());
                    if(p!=null){v.setTranslationX(p.x);v.setScaleX(p.scale);v.setScaleY(p.scale);}
                }
                @Override public void onBackCancelled() {
                    if(!curve.cancel())return;
                    v.animate().translationX(0).scaleX(1).scaleY(1).setDuration(150).start();
                    Log.i("AnimBack","cancel scope=callback");
                }
                @Override public void onBackInvoked() {
                    if(curve.invoke()){v.animate().cancel();Log.i("AnimBack","invoke scope=callback");a.finish();}
                }
            };
            d.registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT,cb);
            return ()->{curve.close();d.unregisterOnBackInvokedCallback(cb);v.animate().cancel();v.setTranslationX(0);v.setScaleX(1);v.setScaleY(1);};
        }
    }
}
