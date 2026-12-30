package com.jarvis.assistant;

import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.graphics.PixelFormat;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.os.IBinder;
import android.provider.Settings;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowManager;

/**
 * Optional sleek Floating Arc Reactor Orb hovering over ANY app (SYSTEM_ALERT_WINDOW).
 * Tap = listen/resume voice, Drag = move anywhere, Long-press = open full HUD.
 */
public final class FloatingOrbService extends Service {
    private static volatile FloatingOrbService instance;
    private WindowManager wm;
    private View orb;
    private WindowManager.LayoutParams params;

    public static void syncState(Context ctx, String state) {
        FloatingOrbService s = instance;
        if (s == null || s.orb == null) return;
        int color = "listening".equals(state) ? 0xFF00E5FF
                : ("speaking".equals(state) ? 0xFFFFD54F
                : ("thinking".equals(state) ? 0xFFB388FF : 0xCC00E5FF));
        s.orb.post(() -> {
            GradientDrawable bg = new GradientDrawable();
            bg.setShape(GradientDrawable.OVAL);
            bg.setColor(0xE0030711);
            bg.setStroke(8, color);
            s.orb.setBackground(bg);
        });
    }

    @Override
    public void onCreate() {
        super.onCreate();
        if (!Settings.canDrawOverlays(this)) {
            stopSelf();
            return;
        }
        instance = this;
        wm = (WindowManager) getSystemService(WINDOW_SERVICE);
        int sizePx = Math.round(54 * getResources().getDisplayMetrics().density);

        orb = new View(this);
        GradientDrawable bg = new GradientDrawable();
        bg.setShape(GradientDrawable.OVAL);
        bg.setColor(0xE0030711);
        bg.setStroke(8, 0xFF00E5FF);
        orb.setBackground(bg);
        orb.setElevation(12f);

        int type = Build.VERSION.SDK_INT >= Build.VERSION_CODES.O
                ? WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
                : WindowManager.LayoutParams.TYPE_PHONE;
        params = new WindowManager.LayoutParams(
                sizePx, sizePx, type,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE,
                PixelFormat.TRANSLUCENT);
        params.gravity = Gravity.TOP | Gravity.START;
        params.x = 24;
        params.y = 320;

        orb.setOnTouchListener(new View.OnTouchListener() {
            private int startX, startY;
            private float touchX, touchY;
            private long downTime;
            private boolean moved;

            @Override
            public boolean onTouch(View v, MotionEvent e) {
                switch (e.getAction()) {
                    case MotionEvent.ACTION_DOWN:
                        startX = params.x; startY = params.y;
                        touchX = e.getRawX(); touchY = e.getRawY();
                        downTime = System.currentTimeMillis();
                        moved = false;
                        return true;
                    case MotionEvent.ACTION_MOVE:
                        int dx = Math.round(e.getRawX() - touchX);
                        int dy = Math.round(e.getRawY() - touchY);
                        if (Math.abs(dx) > 10 || Math.abs(dy) > 10) moved = true;
                        params.x = startX + dx;
                        params.y = startY + dy;
                        if (wm != null) wm.updateViewLayout(orb, params);
                        return true;
                    case MotionEvent.ACTION_UP:
                        long held = System.currentTimeMillis() - downTime;
                        if (!moved) {
                            if (held > 550) {
                                startActivity(new Intent(FloatingOrbService.this, MainActivity.class)
                                        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
                            } else {
                                Intent listen = new Intent(FloatingOrbService.this, JarvisForegroundService.class)
                                        .setAction(JarvisForegroundService.ACTION_LISTEN_NOW);
                                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) startForegroundService(listen);
                                else startService(listen);
                            }
                        }
                        return true;
                }
                return false;
            }
        });

        if (wm != null) wm.addView(orb, params);
    }

    @Override
    public void onDestroy() {
        if (orb != null && wm != null) {
            try { wm.removeView(orb); } catch (Exception ignored) {}
        }
        if (instance == this) instance = null;
        super.onDestroy();
    }

    @Override public IBinder onBind(Intent intent) { return null; }
}
