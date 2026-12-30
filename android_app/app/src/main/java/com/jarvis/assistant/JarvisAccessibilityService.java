package com.jarvis.assistant;

import android.accessibilityservice.AccessibilityService;
import android.view.accessibility.AccessibilityEvent;
import android.view.accessibility.AccessibilityNodeInfo;

/**
 * Optional user-enabled Accessibility Service for safe screen reading & global navigation
 * (Home / Back / Recents / Notifications) and explicit tap-by-text commands.
 */
public final class JarvisAccessibilityService extends AccessibilityService {
    private static volatile JarvisAccessibilityService instance;

    public static JarvisAccessibilityService getInstance() { return instance; }

    @Override
    protected void onServiceConnected() {
        super.onServiceConnected();
        instance = this;
    }

    @Override
    public void onAccessibilityEvent(AccessibilityEvent event) {
        // On-demand reads only — no background tracking or silent logging.
    }

    @Override public void onInterrupt() {}

    @Override
    public void onDestroy() {
        if (instance == this) instance = null;
        super.onDestroy();
    }

    public boolean takeScreenshotCompat() {
        if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.P) {
            return performGlobalAction(GLOBAL_ACTION_TAKE_SCREENSHOT);
        }
        return false;
    }

    public boolean doGlobal(int action) {
        return performGlobalAction(action);
    }

    public String readScreenText(int maxChars) {
        AccessibilityNodeInfo root = getRootInActiveWindow();
        if (root == null) return "";
        StringBuilder sb = new StringBuilder();
        collectText(root, sb, maxChars);
        return sb.toString().trim();
    }

    private void collectText(AccessibilityNodeInfo node, StringBuilder sb, int maxChars) {
        if (node == null || sb.length() >= maxChars) return;
        CharSequence t = node.getText();
        if (t != null && t.length() > 0) sb.append(t).append(" · ");
        else {
            CharSequence d = node.getContentDescription();
            if (d != null && d.length() > 0) sb.append(d).append(" · ");
        }
        for (int i = 0; i < node.getChildCount(); i++) {
            collectText(node.getChild(i), sb, maxChars);
            if (sb.length() >= maxChars) break;
        }
    }

    public boolean clickByText(String labelQuery) {
        AccessibilityNodeInfo root = getRootInActiveWindow();
        if (root == null || labelQuery == null || labelQuery.trim().isEmpty()) return false;
        String q = labelQuery.trim().toLowerCase();
        return findAndClick(root, q);
    }

    private boolean findAndClick(AccessibilityNodeInfo node, String q) {
        if (node == null) return false;
        CharSequence t = node.getText();
        CharSequence d = node.getContentDescription();
        boolean matches = (t != null && t.toString().toLowerCase().contains(q))
                || (d != null && d.toString().toLowerCase().contains(q));
        if (matches) {
            AccessibilityNodeInfo cur = node;
            while (cur != null) {
                if (cur.isClickable()) return cur.performAction(AccessibilityNodeInfo.ACTION_CLICK);
                cur = cur.getParent();
            }
        }
        for (int i = 0; i < node.getChildCount(); i++) {
            if (findAndClick(node.getChild(i), q)) return true;
        }
        return false;
    }
}
