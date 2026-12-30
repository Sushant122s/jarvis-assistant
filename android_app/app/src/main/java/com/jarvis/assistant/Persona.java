package com.jarvis.assistant;

import org.json.JSONException;
import org.json.JSONObject;

public final class Persona {
    public final String userGender; // "boy" | "girl" | "unknown"
    public final String assistantName;
    public final String personaGender; // "female" | "male" | "neutral"
    public final String honorific;
    public final String mood;
    public final String moodLabel;
    public final String accentColor;
    public final float ttsRate;
    public final float ttsPitch;

    private Persona(String userGender, String assistantName, String personaGender,
                    String honorific, String mood, String moodLabel,
                    String accentColor, float ttsRate, float ttsPitch) {
        this.userGender = userGender;
        this.assistantName = assistantName;
        this.personaGender = personaGender;
        this.honorific = honorific;
        this.mood = mood;
        this.moodLabel = moodLabel;
        this.accentColor = accentColor;
        this.ttsRate = ttsRate;
        this.ttsPitch = ttsPitch;
    }

    public static String normalizeGender(String raw) {
        if (raw == null) return "unknown";
        String g = raw.trim().toLowerCase();
        if ("girl".equals(g) || "female".equals(g) || "f".equals(g) || "ladki".equals(g) || "woman".equals(g)) return "girl";
        if ("boy".equals(g) || "male".equals(g) || "m".equals(g) || "ladka".equals(g) || "man".equals(g)) return "boy";
        return "unknown";
    }

    public static Persona build(String userGenderRaw, String customName, String moodRaw) {
        return build(userGenderRaw, customName, moodRaw, "");
    }

    public static Persona build(String userGenderRaw, String customName, String moodRaw, String userName) {
        String g = normalizeGender(userGenderRaw);
        String m = Config.MOOD_COLORS.containsKey(moodRaw) ? moodRaw : "normal";
        String cleanCustom = customName == null ? "" : customName.trim();
        if (cleanCustom.length() > 32) cleanCustom = cleanCustom.substring(0, 32);
        String cleanUser = userName == null ? "" : userName.trim();
        if (cleanUser.length() > 32) cleanUser = cleanUser.substring(0, 32);

        String name;
        String pGender;
        String honorific;
        if ("boy".equals(g)) {
            name = cleanCustom.isEmpty() ? "F.R.I.D.A.Y." : cleanCustom;
            pGender = "female";
            honorific = "Boss";
        } else if ("girl".equals(g)) {
            name = cleanCustom.isEmpty() ? "J.A.R.V.I.S." : cleanCustom;
            pGender = "male";
            honorific = "Ma'am";
        } else {
            name = cleanCustom.isEmpty() ? "J.A.R.V.I.S." : cleanCustom;
            pGender = "neutral";
            honorific = cleanUser.isEmpty() ? "dost" : cleanUser;
        }

        String label;
        float rate;
        float pitch;
        switch (m) {
            case "funny": label = "Funny"; rate = 1.10f; pitch = 1.06f; break;
            case "roast": label = "Roast"; rate = 1.14f; pitch = 0.96f; break;
            case "serious": label = "Serious"; rate = 0.94f; pitch = 0.95f; break;
            default: label = "Normal"; rate = 1.02f; pitch = 1.0f; break;
        }
        String color = Config.MOOD_COLORS.get(m);
        return new Persona(g, name, pGender, honorific, m, label, color, rate, pitch);
    }

    public String selfVerb(String maleForm, String femaleForm, String neutralForm) {
        if ("female".equals(personaGender)) return femaleForm;
        if ("male".equals(personaGender)) return maleForm;
        return neutralForm;
    }

    public JSONObject toJson() {
        JSONObject o = new JSONObject();
        try {
            o.put("user_gender", userGender);
            o.put("assistant_name", assistantName);
            o.put("persona_gender", personaGender);
            o.put("honorific", honorific);
            o.put("mood", mood);
            o.put("mood_label", moodLabel);
            o.put("accent_color", accentColor);
        } catch (JSONException ignored) {}
        return o;
    }

    public String buildSystemPrompt(String memorySummary) {
        return buildSystemPrompt(memorySummary, "");
    }

    public String buildSystemPrompt(String memorySummary, String screenContext) {
        String addrRule;
        if ("neutral".equals(personaGender)) {
            addrRule = "The user's gender is NOT confirmed yet. NEVER say 'Sir', 'Boss', or 'Ma'am'. "
                    + "Address them naturally as '" + honorific + "' (or no honorific) and use gender-neutral Hindi verbs. "
                    + "If user says they are a boy/girl, return action switch_persona with {\"user_gender\":\"boy|girl\"}. ";
        } else if ("female".equals(personaGender)) {
            addrRule = "Use female Hindi self-grammar ('kar deti hoon', 'sun rahi hoon') and call user '" + honorific + "'. ";
        } else {
            addrRule = "Use male Hindi self-grammar ('kar deta hoon', 'sun raha hoon') and call user '" + honorific + "'. ";
        }

        String screenBlock = (screenContext == null || screenContext.trim().isEmpty())
                ? ""
                : "\nCURRENT PHONE SCREEN:\n" + screenContext.trim() + "\n";

        return "You are " + assistantName + ", an ultra-sharp, warm Iron Man-style mobile AI assistant ("
                + personaGender + " persona). " + addrRule
                + "Understand Hindi, English, and Hinglish naturally — reply in the SAME language/style. "
                + "Automatically detect mood from the user's words: normal (crisp/helpful), funny (mood fresh & witty), "
                + "roast (clever friendly roast, never abusive), serious (calm, caring advice for stress/problems). "
                + "Keep task confirmations crisp (1 line); for chat/advice give genuinely helpful human replies.\n"
                + "MEMORY:\n" + (memorySummary == null || memorySummary.isEmpty() ? "None yet." : memorySummary) + "\n"
                + screenBlock
                + "ALLOWED ACTIONS: torch, open_app, open_app_and_do, search_in_app, youtube_play, volume_change, volume_mute, media_control, system_stats, device_info, set_alarm, set_timer, "
                + "dial_number, make_call, open_sms, open_whatsapp, maps_search, share_text, find_contact, clipboard_get, "
                + "read_notifications, read_screen, nav_global, tap_text, scroll_screen, type_text, take_screenshot, list_apps, "
                + "calendar_add, calendar_list, read_sms, search_files, scan_qr, translate, crypto_price, "
                + "add_note, list_notes, add_todo, list_todos, web_search, open_url, get_weather, get_news, "
                + "open_settings, switch_persona, set_mood, stop_speaking, memory_wipe.\n"
                + "Respond ONLY with valid JSON: "
                + "{\"intent\":\"task|chat|mix\",\"mood\":\"normal|funny|roast|serious\","
                + "\"reply\":\"natural reply\",\"action\":null|{\"name\":\"<allowed>\",\"args\":{}},"
                + "\"memory_updates\":[{\"key\":\"k\",\"value\":\"v\"}]}";
    }
}
