package com.jarvis.assistant;

import android.accessibilityservice.AccessibilityService;
import android.os.Bundle;
import android.view.accessibility.AccessibilityEvent;
import android.view.accessibility.AccessibilityNodeInfo;

/**
 * Optional user-enabled Accessibility Service for full voice control INSIDE any app:
 * screen reading, scrolling, typing into focused fields, clicking buttons by label,
 * global navigation (Home / Back / Recents / Notifications), and screenshots.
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
        // On-demand reads only — no silent background keylogging.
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
        if (t != null && t.length() > 0) sb.append(t).append(", ");
        else {
            CharSequence d = node.getContentDescription();
            if (d != null && d.length() > 0) sb.append(d).append(", ");
        }
        for (int i = 0; i < node.getChildCount(); i++) {
            collectText(node.getChild(i), sb, maxChars);
            if (sb.length() >= maxChars) break;
        }
    }

    public boolean scrollScreen(boolean forward) {
        AccessibilityNodeInfo root = getRootInActiveWindow();
        if (root == null) return false;
        AccessibilityNodeInfo scrollable = findScrollable(root);
        if (scrollable == null) return false;
        int act = forward ? AccessibilityNodeInfo.ACTION_SCROLL_FORWARD : AccessibilityNodeInfo.ACTION_SCROLL_BACKWARD;
        return scrollable.performAction(act);
    }

    private AccessibilityNodeInfo findScrollable(AccessibilityNodeInfo node) {
        if (node == null) return null;
        if (node.isScrollable()) return node;
        for (int i = 0; i < node.getChildCount(); i++) {
            AccessibilityNodeInfo hit = findScrollable(node.getChild(i));
            if (hit != null) return hit;
        }
        return null;
    }

    public boolean typeIntoFocused(String text) {
        AccessibilityNodeInfo root = getRootInActiveWindow();
        if (root == null || text == null) return false;
        AccessibilityNodeInfo target = root.findFocus(AccessibilityNodeInfo.FOCUS_INPUT);
        if (target == null) target = findFirstEditable(root);
        if (target == null) return false;
        Bundle args = new Bundle();
        args.putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, text);
        return target.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args);
    }

    private AccessibilityNodeInfo findFirstEditable(AccessibilityNodeInfo node) {
        if (node == null) return null;
        if (node.isEditable()) return node;
        for (int i = 0; i < node.getChildCount(); i++) {
            AccessibilityNodeInfo hit = findFirstEditable(node.getChild(i));
            if (hit != null) return hit;
        }
        return null;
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
