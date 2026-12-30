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
        return readScreenStructured(maxChars);
    }

    /** Structured, deduplicated screen snapshot (app package, inputs, clickable controls, visible text). */
    public String readScreenStructured(int maxChars) {
        AccessibilityNodeInfo root = getRootInActiveWindow();
        if (root == null) return "";
        java.util.LinkedHashSet<String> buttons = new java.util.LinkedHashSet<>();
        java.util.LinkedHashSet<String> texts = new java.util.LinkedHashSet<>();
        java.util.LinkedHashSet<String> inputs = new java.util.LinkedHashSet<>();
        CharSequence pkg = root.getPackageName();
        collectStructured(root, buttons, texts, inputs, 0);

        StringBuilder sb = new StringBuilder();
        if (pkg != null) sb.append("App: ").append(pkg).append("\n");
        if (!inputs.isEmpty()) sb.append("Inputs: ").append(joinCap(inputs, 6, 300)).append("\n");
        if (!buttons.isEmpty()) sb.append("Buttons: ").append(joinCap(buttons, 14, 500)).append("\n");
        if (!texts.isEmpty()) sb.append("Content: ").append(joinCap(texts, 30, Math.max(400, maxChars - sb.length())));
        String out = sb.toString().trim();
        return out.length() > maxChars ? out.substring(0, maxChars) : out;
    }

    private String joinCap(java.util.LinkedHashSet<String> set, int maxItems, int maxChars) {
        StringBuilder sb = new StringBuilder();
        int n = 0;
        for (String item : set) {
            if (n >= maxItems || sb.length() >= maxChars) break;
            if (sb.length() > 0) sb.append(" | ");
            sb.append(item);
            n++;
        }
        return sb.toString();
    }

    private void collectStructured(AccessibilityNodeInfo node, java.util.Set<String> buttons,
                                   java.util.Set<String> texts, java.util.Set<String> inputs, int depth) {
        if (node == null || depth > 22 || texts.size() > 60) return;
        CharSequence t = node.getText();
        CharSequence d = node.getContentDescription();
        String label = (t != null && t.length() > 0) ? t.toString().trim()
                : ((d != null && d.length() > 0) ? d.toString().trim() : "");
        if (!label.isEmpty()) {
            String clean = label.replace('\n', ' ');
            if (clean.length() > 90) clean = clean.substring(0, 90);
            if (node.isEditable()) inputs.add(clean);
            else if (node.isClickable()) buttons.add(clean);
            else texts.add(clean);
        } else if (node.isEditable()) {
            inputs.add("(text box)");
        }
        for (int i = 0; i < node.getChildCount(); i++) {
            collectStructured(node.getChild(i), buttons, texts, inputs, depth + 1);
        }
    }

    /** Auto-tap the first playable video result inside YouTube search (skips ads & search bar). */
    public boolean clickFirstYouTubeVideo() {
        AccessibilityNodeInfo root = getRootInActiveWindow();
        if (root == null) return false;
        CharSequence pkg = root.getPackageName();
        if (pkg == null || !pkg.toString().toLowerCase().contains("youtube")) return false;
        return findYouTubeVideo(root, 0);
    }

    private boolean findYouTubeVideo(AccessibilityNodeInfo node, int depth) {
        if (node == null || depth > 18) return false;
        CharSequence desc = node.getContentDescription();
        if (desc != null) {
            String d = desc.toString().toLowerCase();
            boolean looksLikeVideo = (d.contains("minute") || d.contains("second") || d.contains("views")
                    || d.contains("play video") || d.contains("hour"))
                    && !d.contains("sponsored") && !d.contains("search") && !d.contains("filter")
                    && !d.contains("shorts") && d.length() > 16;
            if (looksLikeVideo) {
                AccessibilityNodeInfo cur = node;
                while (cur != null) {
                    if (cur.isClickable()) return cur.performAction(AccessibilityNodeInfo.ACTION_CLICK);
                    cur = cur.getParent();
                }
            }
        }
        for (int i = 0; i < node.getChildCount(); i++) {
            if (findYouTubeVideo(node.getChild(i), depth + 1)) return true;
        }
        return false;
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
        return typeIntoFocused(text, false);
    }

    public boolean typeIntoFocused(String text, boolean submitEnter) {
        AccessibilityNodeInfo root = getRootInActiveWindow();
        if (root == null || text == null) return false;
        AccessibilityNodeInfo target = root.findFocus(AccessibilityNodeInfo.FOCUS_INPUT);
        if (target == null) target = findFirstEditable(root);
        if (target == null) return false;
        target.performAction(AccessibilityNodeInfo.ACTION_FOCUS);
        target.performAction(AccessibilityNodeInfo.ACTION_CLICK);
        Bundle args = new Bundle();
        args.putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, text);
        boolean typed = target.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args);
        if (typed && submitEnter && android.os.Build.VERSION.SDK_INT >= 30) {
            target.performAction(AccessibilityNodeInfo.AccessibilityAction.ACTION_IME_ENTER.getId());
        }
        return typed;
    }

    /** Try tapping the first matching button/label among multiple candidates. */
    public boolean clickAnyLabel(String... candidates) {
        for (String c : candidates) {
            if (clickByText(c)) return true;
        }
        return false;
    }

    /** Multi-step in-app search: find/tap Search box, type query, press IME Enter/Search. */
    public boolean searchInCurrentApp(String query) {
        if (query == null || query.trim().isEmpty()) return false;
        String q = query.trim();
        AccessibilityNodeInfo root = getRootInActiveWindow();
        if (root == null) return false;
        AccessibilityNodeInfo edit = root.findFocus(AccessibilityNodeInfo.FOCUS_INPUT);
        if (edit == null) edit = findFirstEditable(root);
        if (edit == null) {
            clickAnyLabel("search", "explore", "find", "khoj", "ask meta ai", "type a message");
            try { Thread.sleep(700); } catch (InterruptedException ignored) {}
        }
        boolean typed = typeIntoFocused(q, true);
        if (typed) {
            try { Thread.sleep(600); } catch (InterruptedException ignored) {}
            // Some apps ignore IME_ENTER — tap an explicit "Search" / "Go" / "Send" button if still shown
            clickAnyLabel("search " + q.toLowerCase(), "go", "submit", "enter");
        }
        return typed;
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
