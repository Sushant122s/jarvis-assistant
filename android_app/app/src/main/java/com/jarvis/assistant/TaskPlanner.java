package com.jarvis.assistant;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * Phase C pure-Java multi-step Hinglish/English/Hindi task planner & clarification helper.
 * Produces structured permission-aware step plans without executing actions directly.
 */
public final class TaskPlanner {
    public static final class Step {
        public final int index;
        public final String text;
        public final String intent;
        public final String actionName;
        public final JSONObject args;
        public final boolean requiresConfirm;
        public final String status; // "planned" | "awaiting_confirmation" | "needs_clarification"
        public final String clarification;

        public Step(int index, String text, String intent, String actionName, JSONObject args,
                    boolean requiresConfirm, String status, String clarification) {
            this.index = index;
            this.text = text;
            this.intent = intent;
            this.actionName = actionName;
            this.args = args == null ? new JSONObject() : args;
            this.requiresConfirm = requiresConfirm;
            this.status = status;
            this.clarification = clarification;
        }

        public JSONObject toJson() {
            JSONObject o = new JSONObject();
            try {
                o.put("index", index);
                o.put("text", text);
                o.put("intent", intent);
                o.put("action", actionName == null ? JSONObject.NULL : actionName);
                o.put("args", args);
                o.put("requires_confirm", requiresConfirm);
                o.put("status", status);
                o.put("clarification", clarification == null ? JSONObject.NULL : clarification);
            } catch (JSONException ignored) {}
            return o;
        }
    }

    public static final class Plan {
        public final String raw;
        public final boolean multiStep;
        public final boolean needsClarification;
        public final String clarification;
        public final boolean requiresConfirm;
        public final List<Step> steps;

        public Plan(String raw, boolean multiStep, boolean needsClarification, String clarification,
                    boolean requiresConfirm, List<Step> steps) {
            this.raw = raw;
            this.multiStep = multiStep;
            this.needsClarification = needsClarification;
            this.clarification = clarification;
            this.requiresConfirm = requiresConfirm;
            this.steps = steps;
        }

        public JSONObject toJson() {
            JSONObject o = new JSONObject();
            JSONArray arr = new JSONArray();
            for (Step s : steps) arr.put(s.toJson());
            try {
                o.put("ok", true);
                o.put("raw", raw);
                o.put("multi_step", multiStep);
                o.put("needs_clarification", needsClarification);
                o.put("clarification", clarification == null ? JSONObject.NULL : clarification);
                o.put("requires_confirm", requiresConfirm);
                o.put("steps", arr);
            } catch (JSONException ignored) {}
            return o;
        }
    }

    private static final Set<String> SENSITIVE_ACTIONS = new HashSet<>(Arrays.asList(
            "make_call", "open_whatsapp", "open_sms", "send_sms", "power_action", "memory_wipe"));

    private static final Pattern SPLIT_PAT = Pattern.compile(
            "\\s+(?:aur\\s+uske\\s+baad|uske\\s+baad|and\\s+then|and\\s+after\\s+that|phir|fir|then|उसके\\s+बाद|फिर)\\s+",
            Pattern.CASE_INSENSITIVE);

    private static final Pattern LEAD_PAT = Pattern.compile(
            "^(?:hey\\s+)?(?:jarvis|friday|bhai|yaar|please|bro|zara)[\\s,]+",
            Pattern.CASE_INSENSITIVE);

    private static final Pattern WA_HI_PAT = Pattern.compile(
            "(?:whatsapp|wa)\\s+(?:par|pe|mein|me|on)?\\s*(.+?)\\s+ko\\s+(?:message|msg|sandesh)\\s+(?:bhejo|send\\s*karo|likho|karo)\\s*(?:ki|that|:)?\\s*(.*)$",
            Pattern.CASE_INSENSITIVE);
    private static final Pattern WA_HI_ALT_PAT = Pattern.compile(
            "^(.+?)\\s+ko\\s+(?:whatsapp|wa)\\s+(?:par|pe|mein|me)?\\s*(?:message|msg|sandesh)\\s+(?:bhejo|send\\s*karo|likho|karo)\\s*(?:ki|that|:)?\\s*(.*)$",
            Pattern.CASE_INSENSITIVE);
    private static final Pattern WA_EN_PAT = Pattern.compile(
            "(?:send|message)\\s+(?:a\\s+)?(?:whatsapp|wa)?\\s*(?:message|msg)?\\s*(?:to|on\\s+whatsapp\\s+to)\\s+(.+?)\\s+(?:saying|that|message|:)\\s+(.+)$",
            Pattern.CASE_INSENSITIVE);

    private static final Pattern CALL_HI_PAT = Pattern.compile(
            "^(.+?)\\s+ko\\s+(?:phone\\s*lagao|call\\s*lagao|call\\s*karo|phone\\s*karo|call|dial)$",
            Pattern.CASE_INSENSITIVE);
    private static final Pattern CALL_EN_PAT = Pattern.compile(
            "^(?:call|dial|phone)\\s+(.+)$", Pattern.CASE_INSENSITIVE);

    private static final Pattern BRIGHT_LEVEL_PAT = Pattern.compile(
            "\\bbrightness\\s*(?:set|to|ko)?\\s*(\\d{1,3})\\s*%?\\b", Pattern.CASE_INSENSITIVE);
    private static final Pattern BRIGHT_UP_PAT = Pattern.compile(
            "\\bbrightness\\b.*\\b(up|badhao|badha|tez|increase|zyada|high)\\b", Pattern.CASE_INSENSITIVE);
    private static final Pattern BRIGHT_DOWN_PAT = Pattern.compile(
            "\\bbrightness\\b.*\\b(down|kam|low|decrease|ghatao)\\b", Pattern.CASE_INSENSITIVE);

    private static final Pattern BARE_CALL_PAT = Pattern.compile(
            "^(?:phone\\s*lagao|call\\s*karo|call\\s*lagao|dial\\s*karo|call)$", Pattern.CASE_INSENSITIVE);
    private static final Pattern BARE_WA_PAT = Pattern.compile(
            "^(?:whatsapp\\s*(?:par|pe)?\\s*)?(?:message|msg)\\s*(?:bhejo|send\\s*karo|likho)$", Pattern.CASE_INSENSITIVE);
    private static final Pattern BARE_SONG_PAT = Pattern.compile(
            "^(?:koi\\s+|ek\\s+)?(?:gaana|song|music)\\s*(?:chalao|chala|bajao|baja|play|sunao)$", Pattern.CASE_INSENSITIVE);
    private static final Pattern BARE_ALARM_PAT = Pattern.compile(
            "^(?:ek\\s+)?alarm\\s*(?:lagao|set\\s*karo|banao|set)$", Pattern.CASE_INSENSITIVE);

    private TaskPlanner() {}

    public static boolean isSensitiveAction(String actionName) {
        return actionName != null && SENSITIVE_ACTIONS.contains(actionName);
    }

    private static String cleanLead(String text) {
        if (text == null) return "";
        return LEAD_PAT.matcher(text.trim()).replaceFirst("").trim();
    }

    private static String trimPunct(String s) {
        if (s == null) return "";
        return s.replaceAll("^[\\s,.;:!?]+|[\\s,.;:!?]+$", "");
    }

    public static List<String> splitSteps(String text) {
        List<String> out = new ArrayList<>();
        if (text == null || text.trim().isEmpty()) return out;
        String[] parts = SPLIT_PAT.split(text.trim());
        for (String p : parts) {
            String cleaned = trimPunct(p);
            if (!cleaned.isEmpty()) out.add(cleaned);
        }
        if (out.isEmpty()) out.add(text.trim());
        return out;
    }

    public static JSONObject extractWhatsAppMessage(String text) {
        String clean = cleanLead(text);
        for (Pattern pat : new Pattern[]{WA_HI_PAT, WA_HI_ALT_PAT, WA_EN_PAT}) {
            Matcher m = pat.matcher(clean);
            if (m.find()) {
                String contact = trimPunct(m.group(1));
                String message = trimPunct(m.group(2));
                if (!contact.isEmpty()) {
                    JSONObject o = new JSONObject();
                    try {
                        o.put("contact", contact);
                        o.put("message", message);
                    } catch (JSONException ignored) {}
                    return o;
                }
            }
        }
        return null;
    }

    public static JSONObject extractCallTarget(String text) {
        String clean = cleanLead(text);
        if (BARE_CALL_PAT.matcher(clean).matches()) return null;
        Matcher m = CALL_HI_PAT.matcher(clean);
        if (m.find()) {
            String who = trimPunct(m.group(1));
            if (who.length() >= 2) {
                JSONObject o = new JSONObject();
                try { o.put("contact", who); } catch (JSONException ignored) {}
                return o;
            }
        }
        Matcher m2 = CALL_EN_PAT.matcher(clean);
        if (m2.find()) {
            String who = trimPunct(m2.group(1));
            String wl = who.toLowerCase(Locale.ROOT);
            if (who.length() >= 2 && !wl.equals("karo") && !wl.equals("lagao") && !wl.equals("me") && !wl.equals("back")) {
                JSONObject o = new JSONObject();
                try { o.put("contact", who); } catch (JSONException ignored) {}
                return o;
            }
        }
        return null;
    }

    public static JSONObject extractBrightnessCmd(String text) {
        String lower = text == null ? "" : text.toLowerCase(Locale.ROOT);
        if (!lower.contains("brightness")) return null;
        JSONObject o = new JSONObject();
        try {
            Matcher m = BRIGHT_LEVEL_PAT.matcher(lower);
            if (m.find()) {
                int lvl = Math.max(0, Math.min(100, Integer.parseInt(m.group(1))));
                o.put("level", lvl);
                return o;
            }
            if (BRIGHT_UP_PAT.matcher(lower).find()) {
                o.put("delta", 20);
                return o;
            }
            if (BRIGHT_DOWN_PAT.matcher(lower).find()) {
                o.put("delta", -20);
                return o;
            }
        } catch (JSONException | NumberFormatException ignored) {}
        return null;
    }

    public static String detectClarification(String text) {
        String clean = trimPunct(cleanLead(text));
        if (clean.isEmpty()) return null;
        if (BARE_CALL_PAT.matcher(clean).matches()) {
            return "Kisko call lagana hai — contact ka naam ya number batao.";
        }
        if (BARE_WA_PAT.matcher(clean).matches()) {
            return "WhatsApp par kisko message bhejna hai aur kya likhna hai?";
        }
        JSONObject wa = extractWhatsAppMessage(clean);
        if (wa != null && wa.optString("message", "").isEmpty()) {
            return wa.optString("contact") + " ko WhatsApp par kya message bhejna hai?";
        }
        if (BARE_SONG_PAT.matcher(clean).matches()) {
            return "Kaunsa gaana ya artist play karna hai?";
        }
        if (BARE_ALARM_PAT.matcher(clean).matches()) {
            return "Kitne baje ka alarm lagana hai?";
        }
        return null;
    }

    public static Plan buildPlan(String text, String mood, Persona persona) {
        String raw = text == null ? "" : text.trim();
        if (raw.isEmpty()) {
            return new Plan("", false, true, "Kuch bolo ya type karo — main ready hoon.", false, new ArrayList<>());
        }
        List<String> chunks = splitSteps(raw);
        List<Step> steps = new ArrayList<>();
        boolean anyConfirm = false;
        String firstClar = null;

        for (int i = 0; i < chunks.size(); i++) {
            String chunk = chunks.get(i);
            int idx = i + 1;
            String clar = detectClarification(chunk);
            if (clar != null) {
                if (firstClar == null) firstClar = clar;
                steps.add(new Step(idx, chunk, "clarify", null, new JSONObject(), false, "needs_clarification", clar));
                continue;
            }
            JSONObject wa = extractWhatsAppMessage(chunk);
            if (wa != null) {
                anyConfirm = true;
                steps.add(new Step(idx, chunk, "task", "open_whatsapp", wa, true, "awaiting_confirmation", null));
                continue;
            }
            JSONObject callT = extractCallTarget(chunk);
            if (callT != null) {
                anyConfirm = true;
                steps.add(new Step(idx, chunk, "task", "make_call", callT, true, "awaiting_confirmation", null));
                continue;
            }
            JSONObject br = extractBrightnessCmd(chunk);
            if (br != null) {
                steps.add(new Step(idx, chunk, "task", "set_brightness", br, false, "planned", null));
                continue;
            }
            IntentRouter.Route r = IntentRouter.route(chunk, mood, "phone", persona);
            boolean needConf = isSensitiveAction(r.actionName);
            if (needConf) anyConfirm = true;
            steps.add(new Step(idx, chunk, r.intent, r.actionName, r.actionArgs, needConf,
                    needConf ? "awaiting_confirmation" : "planned", null));
        }

        return new Plan(raw, steps.size() > 1, firstClar != null, firstClar, anyConfirm, steps);
    }
}
