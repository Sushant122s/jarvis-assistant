package com.jarvis.assistant;

import java.util.Arrays;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.json.JSONException;
import org.json.JSONObject;

public final class IntentRouter {
    public static final class Route {
        public final boolean empty;
        public final String intent;
        public final String mood;
        public final boolean moodChanged;
        public final String target; // "phone" | "laptop"
        public final String actionName;
        public final JSONObject actionArgs;
        public final String localReply;
        public final boolean needsLlm;

        public Route(boolean empty, String intent, String mood, boolean moodChanged, String target,
                     String actionName, JSONObject actionArgs, String localReply, boolean needsLlm) {
            this.empty = empty;
            this.intent = intent;
            this.mood = mood;
            this.moodChanged = moodChanged;
            this.target = target;
            this.actionName = actionName;
            this.actionArgs = actionArgs == null ? new JSONObject() : actionArgs;
            this.localReply = localReply;
            this.needsLlm = needsLlm;
        }
    }

    private static final Set<String> STOP_WORDS = new HashSet<>(Arrays.asList(
            "stop", "chup", "ruko", "bas", "quiet", "silence", "shut up"));

    private static final String[] APPS = {
            "whatsapp", "youtube", "chrome", "camera", "instagram", "spotify",
            "calculator", "settings", "clock", "maps", "gmail", "gallery", "telegram"
    };

    private static final Pattern LAPTOP_HINT = Pattern.compile("\\b(laptop|pc|computer|desktop)\\s*(par|pe|mein|on)?\\b", Pattern.CASE_INSENSITIVE);
    private static final Pattern SERIOUS_CUE = Pattern.compile("\\b(tension|stress|sad|dukhi|dimaag kharab|dimag kharab|pareshan|thak gaya|thak gayi|exam|urgent)\\b", Pattern.CASE_INSENSITIVE);
    private static final Pattern ROAST_CUE = Pattern.compile("\\b(roast|aukaat|aukad|bakwas|savage|troll|beizzat)\\b", Pattern.CASE_INSENSITIVE);
    private static final Pattern FUNNY_CUE = Pattern.compile("\\b(bore|bored|joke|chutkula|hasao|hansao|funny|masti|bakchodi|lol|haha)\\b", Pattern.CASE_INSENSITIVE);
    private static final Pattern TIMER_PAT = Pattern.compile("(\\d+)\\s*(sec|second|seconds|min|minute|minutes|hr|hour|hours|ghanta)", Pattern.CASE_INSENSITIVE);
    private static final Pattern ALARM_PAT = Pattern.compile("(\\d{1,2})(?::(\\d{2}))?\\s*(am|pm)?", Pattern.CASE_INSENSITIVE);
    private static final Pattern PHONE_NUM = Pattern.compile("(\\+?\\d[\\d\\s-]{5,14})");
    private static final Pattern URL_PAT = Pattern.compile("(https?://\\S+)");

    private static JSONObject args(Object... kv) {
        JSONObject o = new JSONObject();
        try {
            for (int i = 0; i + 1 < kv.length; i += 2) o.put(String.valueOf(kv[i]), kv[i + 1]);
        } catch (JSONException ignored) {}
        return o;
    }

    public static Route route(String rawText, String currentMood, String defaultTarget, Persona persona) {
        String text = rawText == null ? "" : rawText.trim();
        String mood = Config.MOOD_COLORS.containsKey(currentMood) ? currentMood : "normal";
        String target = "laptop".equals(defaultTarget) ? "laptop" : "phone";
        String honorific = persona == null ? "Boss" : persona.honorific;

        if (text.isEmpty()) {
            return new Route(true, "chat", mood, false, target, null, null,
                    "Boliye " + honorific + ", main ready hoon.", false);
        }

        String lower = text.toLowerCase(Locale.ROOT).replaceAll("^[\\s.,!?]+|[\\s.,!?]+$", "");

        // Explicit laptop auto-routing
        if (LAPTOP_HINT.matcher(lower).find()) {
            target = "laptop";
        }

        // Stop speaking
        if (STOP_WORDS.contains(lower)) {
            return new Route(false, "task", mood, false, target, "stop_speaking", args(), "Ruk gayi, " + honorific + ".", false);
        }

        // Persona switch
        if (lower.matches(".*\\b(main ladki hoon|i am a girl|jarvis ban jao|male mode)\\b.*")) {
            return new Route(false, "task", mood, false, "phone", "switch_persona", args("user_gender", "girl"), null, false);
        }
        if (lower.matches(".*\\b(main ladka hoon|i am a boy|friday ban jao|female mode)\\b.*")) {
            return new Route(false, "task", mood, false, "phone", "switch_persona", args("user_gender", "boy"), null, false);
        }

        // Explicit mood switches
        if (lower.matches(".*\\b(roast mode|roast mode on|beizzati mode)\\b.*")) {
            return new Route(false, "task", "roast", true, "phone", "set_mood", args("mood", "roast"),
                    "Roast mode ON, " + honorific + ". Dil thaam lijiye!", false);
        }
        if (lower.matches(".*\\b(funny mode|majakiya mode|comedy mode|masti mode)\\b.*")) {
            return new Route(false, "task", "funny", true, "phone", "set_mood", args("mood", "funny"),
                    "Majakiya mode unlocked, " + honorific + "!", false);
        }
        if (lower.matches(".*\\b(serious mode|serious ho jao|focus mode|calm mode)\\b.*")) {
            return new Route(false, "task", "serious", true, "phone", "set_mood", args("mood", "serious"),
                    "Serious mode active, " + honorific + ". Full focus.", false);
        }
        if (lower.matches(".*\\b(normal mode|default mode|normal ho jao|reset mood)\\b.*")) {
            return new Route(false, "task", "normal", true, "phone", "set_mood", args("mood", "normal"),
                    "Normal mode active, " + honorific + ".", false);
        }

        // Implicit mood cue
        String detectedMood = mood;
        boolean cueHit = false;
        if (SERIOUS_CUE.matcher(lower).find()) { detectedMood = "serious"; cueHit = true; }
        else if (ROAST_CUE.matcher(lower).find()) { detectedMood = "roast"; cueHit = true; }
        else if (FUNNY_CUE.matcher(lower).find()) { detectedMood = "funny"; cueHit = true; }

        // If explicitly targeted at laptop, forward command straight to Windows Jarvis.exe
        if ("laptop".equals(target) && !"phone".equals(defaultTarget) || LAPTOP_HINT.matcher(lower).find()) {
            return new Route(false, cueHit ? "mix" : "task", detectedMood, !detectedMood.equals(mood),
                    "laptop", "remote_laptop_chat", args("text", text), null, false);
        }

        // Phone local task matching
        String actName = null;
        JSONObject actArgs = null;

        if (lower.matches(".*\\b(torch|flashlight|flash light)\\b.*")) {
            boolean turnOff = lower.matches(".*\\b(off|band|close)\\b.*");
            actName = "torch";
            actArgs = args("on", !turnOff);
        } else if (lower.matches(".*\\b(mute|unmute|awaaz band)\\b.*")) {
            actName = "volume_mute";
            actArgs = args();
        } else if (lower.matches(".*\\b(volume|awaaz|sound)\\b.*\\b(up|badhao|badha|tez|zyada)\\b.*")) {
            actName = "volume_change";
            actArgs = args("delta", 2);
        } else if (lower.matches(".*\\b(volume|awaaz|sound)\\b.*\\b(down|kam|dhire|low)\\b.*")) {
            actName = "volume_change";
            actArgs = args("delta", -2);
        } else if (lower.contains("timer")) {
            Matcher m = TIMER_PAT.matcher(lower);
            int secs = 60;
            if (m.find()) {
                int v = Integer.parseInt(m.group(1));
                String u = m.group(2).toLowerCase(Locale.ROOT);
                secs = u.startsWith("h") || u.startsWith("g") ? v * 3600 : (u.startsWith("m") ? v * 60 : v);
            }
            actName = "set_timer";
            actArgs = args("seconds", secs, "label", "Jarvis Timer");
        } else if (lower.contains("alarm")) {
            Matcher m = ALARM_PAT.matcher(lower);
            int hour = 7;
            int min = 0;
            if (m.find()) {
                hour = Integer.parseInt(m.group(1));
                min = m.group(2) != null ? Integer.parseInt(m.group(2)) : 0;
                String ap = m.group(3);
                if (ap != null && ap.equalsIgnoreCase("pm") && hour < 12) hour += 12;
                if (ap != null && ap.equalsIgnoreCase("am") && hour == 12) hour = 0;
            }
            actName = "set_alarm";
            actArgs = args("hour", Math.max(0, Math.min(23, hour)), "minute", Math.max(0, Math.min(59, min)));
        } else if (lower.matches(".*\\b(battery|storage|status|health)\\b.*")) {
            actName = "system_stats";
            actArgs = args();
        } else if (lower.matches(".*\\b(weather|mausam|temperature)\\b.*")) {
            actName = "get_weather";
            actArgs = args();
        } else if (lower.matches(".*\\b(news|khabar|headlines)\\b.*")) {
            actName = "get_news";
            actArgs = args();
        } else if (lower.matches(".*\\b(call|dial|phone lagao)\\b.*")) {
            Matcher m = PHONE_NUM.matcher(text);
            if (m.find()) {
                String num = m.group(1).replaceAll("[\\s-]", "");
                actName = "make_call";
                actArgs = args("number", num);
            } else {
                actName = "dial_number";
                actArgs = args("number", "");
            }
        } else if (lower.matches(".*\\b(gaana|song|music)\\b.*\\b(baja|chala|play|laga)\\b.*")) {
            actName = "web_search";
            actArgs = args("engine", "youtube", "query", "trending hindi songs");
        } else if (lower.matches(".*\\b(youtube|google)\\b.*\\b(search|chala|kholo|play)\\b.*")) {
            String eng = lower.contains("youtube") ? "youtube" : "google";
            String q = text.replaceAll("(?i)\\b(youtube|google|par|pe|search|chala|chalao|kholo|play|karo|kar)\\b", " ")
                    .replaceAll("\\s+", " ").trim();
            actName = "web_search";
            actArgs = args("engine", eng, "query", q.isEmpty() ? "music" : q);
        } else if (lower.matches(".*\\b(open|kholo|khol|launch|start)\\b.*")) {
            for (String app : APPS) {
                if (lower.contains(app)) {
                    actName = "open_app";
                    actArgs = args("app", app);
                    break;
                }
            }
        } else {
            Matcher um = URL_PAT.matcher(text);
            if (um.find()) {
                actName = "open_url";
                actArgs = args("url", um.group(1));
            }
        }

        if (actName != null) {
            String prefix = cueHit ? ("serious".equals(detectedMood)
                    ? "Samajh sakti hoon, " + honorific + ". "
                    : "Vibe mode ON, " + honorific + "! ") : null;
            return new Route(false, cueHit ? "mix" : "task", detectedMood, !detectedMood.equals(mood),
                    "phone", actName, actArgs, prefix, false);
        }

        String offlineReply;
        switch (detectedMood) {
            case "funny":
                offlineReply = honorific + ", offline mode mein bhi full comedy vibe ready hai! Settings mein free Gemini key daaloge toh aur mazza aayega.";
                break;
            case "roast":
                offlineReply = honorific + ", roast chahiye toh pehle Gemini key setup karo — itni aalas sahi nahi!";
                break;
            case "serious":
                offlineReply = "Main yahin hoon, " + honorific + ". Offline phone commands aur notes sab active hain.";
                break;
            default:
                offlineReply = "Online hoon, " + honorific + ". Phone controls ready hain; smart AI chat ke liye Settings mein free Gemini key add kar do.";
                break;
        }
        return new Route(false, "chat", detectedMood, !detectedMood.equals(mood), "phone", null, null, offlineReply, true);
    }
}
