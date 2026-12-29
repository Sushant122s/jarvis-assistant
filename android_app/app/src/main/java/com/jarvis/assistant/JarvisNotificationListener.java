package com.jarvis.assistant;

import android.app.Notification;
import android.os.Bundle;
import android.service.notification.NotificationListenerService;
import android.service.notification.StatusBarNotification;
import java.util.ArrayList;
import java.util.List;

/**
 * Optional user-enabled Notification Listener storing up to 25 recent titles in RAM only
 * (cleared on privacy wipe / app stop — never uploaded to any third-party server).
 */
public final class JarvisNotificationListener extends NotificationListenerService {
    private static final int MAX_ITEMS = 25;
    private static final List<String> RECENT = new ArrayList<>();
    private static volatile boolean connected = false;

    public static boolean isConnected() { return connected; }

    public static synchronized List<String> getRecent(int limit) {
        int n = Math.min(Math.max(1, limit), RECENT.size());
        return new ArrayList<>(RECENT.subList(0, n));
    }

    public static synchronized void clearAll() {
        RECENT.clear();
    }

    @Override public void onListenerConnected() { connected = true; }
    @Override public void onListenerDisconnected() { connected = false; }

    @Override
    public void onNotificationPosted(StatusBarNotification sbn) {
        if (sbn == null || sbn.getNotification() == null) return;
        if (getPackageName().equals(sbn.getPackageName())) return;
        Bundle extras = sbn.getNotification().extras;
        if (extras == null) return;
        CharSequence title = extras.getCharSequence(Notification.EXTRA_TITLE);
        CharSequence text = extras.getCharSequence(Notification.EXTRA_TEXT);
        if (title == null && text == null) return;
        String entry = (title == null ? "" : title.toString()) + (text == null ? "" : ": " + text);
        entry = entry.trim();
        if (entry.length() > 140) entry = entry.substring(0, 140);
        synchronized (JarvisNotificationListener.class) {
            RECENT.add(0, entry);
            while (RECENT.size() > MAX_ITEMS) RECENT.remove(RECENT.size() - 1);
        }
    }
}
